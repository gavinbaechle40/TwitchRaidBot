from __future__ import annotations

from enum import Enum
from pathlib import Path
import json
import os
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import cv2
import keyboard
import numpy as np
import psutil
from flask import Flask, jsonify, request, send_from_directory

from capture import capture_region, capture_source, get_capture_backend, get_capture_bounds, get_obs_status, load_config
from ocr_reader import (
    configure_tesseract,
    keyword_match,
    read_stable_number,
    read_text_from_image,
)
from tracker import (
    add_raid,
    change_reds,
    delete_raid,
    load_session,
    set_error,
    set_money_value,
    set_reds,
    start_new_session,
    totals,
    undo_last_raid,
    update_raid,
)


app = Flask(__name__)
CONFIG = load_config()
configure_tesseract(CONFIG)


class ResultState(Enum):
    WAITING = "waiting"
    READING = "reading"
    RECORDED = "recorded"


STATE = ResultState.WAITING
LAST_RESULT_TIME = 0.0
TRACKER_LOCK = threading.Lock()
OCR_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="abi-ocr")
RAID_FUTURE = None
PROCESS = psutil.Process(os.getpid())
PROCESS.cpu_percent(None)
RESULT_CACHE = {"hash": None, "visible": False, "score": 0.0, "ocr_at": 0.0}
REGION_HASHES = {}
PERF = {"capture_checks": 0, "unchanged_skips": 0, "ocr_runs": 0, "template_checks": 0}

DIAGNOSTICS_LOCK = threading.RLock()
DIAGNOSTICS = {
    "projector_detected": False,
    "obs": {},
    "capture_bounds": None,
    "koen_screen_detected": False,
    "koen_layout": None,
    "stash_screen_detected": False,
    "stash_layout": None,
    "results_screen_detected": False,
    "last_ocr_field": None,
    "last_ocr_value": None,
    "last_ocr_confidence": None,
    "last_ocr_candidates": [],
    "last_ocr_layout": None,
    "last_result_method": None,
    "last_result_keyword": None,
    "last_result_confidence": None,
    "last_raid_recorded": None,
    "last_scan_at": None,
    "capture_backend": None,
    "process_cpu_percent": 0.0,
    "process_memory_mb": 0.0,
    "template_checks": 0,
    "ocr_runs": 0,
    "unchanged_frame_skips": 0,
    "current_poll_seconds": None,
    "last_cycle_ms": None,
}


def update_diagnostics(**changes) -> None:
    with DIAGNOSTICS_LOCK:
        DIAGNOSTICS.update(changes)
        DIAGNOSTICS["last_scan_at"] = time.time()


def diagnostics_snapshot() -> dict:
    with DIAGNOSTICS_LOCK:
        return dict(DIAGNOSTICS)


def quick_frame_hash(image: np.ndarray) -> int:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    tiny = cv2.resize(gray, (24, 14), interpolation=cv2.INTER_AREA)
    return hash(tiny.tobytes())


def region_changed(key: str, image: np.ndarray) -> bool:
    value = quick_frame_hash(image)
    previous = REGION_HASHES.get(key)
    REGION_HASHES[key] = value
    changed = previous != value
    if not changed:
        PERF["unchanged_skips"] += 1
    return changed


def performance_watcher_loop() -> None:
    while True:
        try:
            memory_mb = PROCESS.memory_info().rss / (1024 * 1024)
            cpu = PROCESS.cpu_percent(None)
            update_diagnostics(
                capture_backend=get_capture_backend(CONFIG),
                obs=get_obs_status(),
                process_cpu_percent=round(cpu, 1),
                process_memory_mb=round(memory_mb, 1),
                template_checks=PERF["template_checks"],
                ocr_runs=PERF["ocr_runs"],
                unchanged_frame_skips=PERF["unchanged_skips"],
            )
        except Exception:
            pass
        time.sleep(1.0)


def load_template(path: str):
    image = cv2.imread(path)
    if image is None:
        raise FileNotFoundError(f"Template could not be loaded: {path}")
    return image


RESULTS_HEADER = load_template(CONFIG["templates"]["results_header"])
EXTRACTED_TEMPLATE = load_template(CONFIG["templates"]["extracted"])
FAILED_TEMPLATE = load_template(CONFIG["templates"]["failed"])
KOEN_ANCHOR_TEMPLATE = load_template(CONFIG["templates"]["koen_anchor"])
STASH_ANCHOR_TEMPLATE = load_template(CONFIG["templates"]["stash_anchor"])


def template_score(image, template) -> float:
    gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray_template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

    if (
        gray_image.shape[0] < gray_template.shape[0]
        or gray_image.shape[1] < gray_template.shape[1]
    ):
        return 0.0

    result = cv2.matchTemplate(
        gray_image, gray_template, cv2.TM_CCOEFF_NORMED
    )
    _, maximum_score, _, _ = cv2.minMaxLoc(result)
    return float(maximum_score)


def result_screen_visible() -> tuple[bool, float]:
    image = capture_region(CONFIG["regions"]["result_status"])
    PERF["capture_checks"] += 1
    frame_hash = quick_frame_hash(image)

    if RESULT_CACHE["hash"] == frame_hash:
        PERF["unchanged_skips"] += 1
        visible = bool(RESULT_CACHE["visible"])
        update_diagnostics(results_screen_detected=visible)
        return visible, float(RESULT_CACHE["score"])

    RESULT_CACHE["hash"] = frame_hash
    PERF["template_checks"] += 1
    score = template_score(image, RESULTS_HEADER)
    threshold = float(CONFIG.get("template_threshold", 0.88))
    visible = score >= threshold

    # OCR fallback is intentionally rate-limited because Tesseract is the
    # most CPU-intensive part of the tracker.
    now = time.monotonic()
    ocr_interval = float(CONFIG.get("result_ocr_fallback_interval_seconds", 2.0))
    near_threshold = score >= threshold - float(CONFIG.get("near_match_margin", 0.10))
    if not visible and near_threshold and now - RESULT_CACHE["ocr_at"] >= ocr_interval:
        RESULT_CACHE["ocr_at"] = now
        PERF["ocr_runs"] += 1
        text, _ = read_text_from_image(image)
        result, _ = keyword_match(
            text,
            CONFIG.get("result_keywords", {}).get("success", []),
            CONFIG.get("result_keywords", {}).get("failure", []),
        )
        visible = result is not None
        if visible:
            score = float(CONFIG.get("ocr_keyword_confidence", 0.93))

    RESULT_CACHE["visible"] = visible
    RESULT_CACHE["score"] = score
    update_diagnostics(results_screen_detected=visible)
    return visible, score


def classify_result() -> tuple[str | None, float, str, str | None]:
    image = capture_region(CONFIG["regions"]["result_status"])
    extracted_score = template_score(image, EXTRACTED_TEMPLATE)
    failed_score = template_score(image, FAILED_TEMPLATE)
    threshold = float(CONFIG.get("template_threshold", 0.88))

    PERF["ocr_runs"] += 1
    text, _ = read_text_from_image(image)
    ocr_result, keyword = keyword_match(
        text,
        CONFIG.get("result_keywords", {}).get("success", []),
        CONFIG.get("result_keywords", {}).get("failure", []),
    )

    template_result = (
        "extracted" if extracted_score >= failed_score else "failed"
    )
    template_confidence = max(extracted_score, failed_score)
    template_valid = template_confidence >= threshold

    # Agreement between OCR and the visual template is strongest.
    if ocr_result is not None and template_valid and ocr_result == template_result:
        return (
            ocr_result,
            max(template_confidence, float(CONFIG.get("ocr_keyword_confidence", 0.93))),
            "template+ocr",
            keyword,
        )

    # Explicit OCR keywords take priority when visual result screens vary.
    if ocr_result is not None:
        return (
            ocr_result,
            float(CONFIG.get("ocr_keyword_confidence", 0.93)),
            "ocr",
            keyword,
        )

    if template_valid:
        return template_result, template_confidence, "template", None

    return None, template_confidence, "unclassified", None



def money_layouts(field: str) -> list[dict]:
    layouts = CONFIG.get("money_layouts", {}).get(field, [])
    if layouts:
        return [layout for layout in layouts if layout.get("enabled", True)]

    # Backward compatibility for older calibrations.
    value_region = CONFIG.get("regions", {}).get(f"{field}_value")
    anchor_region = CONFIG.get("regions", {}).get(f"{field}_anchor")
    template_path = CONFIG.get("templates", {}).get(f"{field}_anchor")
    if value_region and anchor_region and template_path:
        return [{
            "name": "Primary",
            "enabled": True,
            "value_region": value_region,
            "anchor_region": anchor_region,
            "anchor_template": template_path,
        }]
    return []


def load_layout_template(layout: dict):
    path = layout.get("anchor_template")
    if not path:
        return None
    return cv2.imread(path)


def visible_money_layout(field: str) -> tuple[dict | None, float]:
    best_layout = None
    best_score = 0.0
    threshold = float(CONFIG.get("template_threshold", 0.88))

    for index, layout in enumerate(money_layouts(field)):
        region = layout.get("anchor_region")
        template = load_layout_template(layout)
        if not region or template is None:
            continue

        image = capture_region(region)
        cache_key = f"{field}_anchor_{index}"
        if not region_changed(cache_key, image):
            cached_name = diagnostics_snapshot().get(f"{field}_layout")
            if cached_name == layout.get("name"):
                return layout, 1.0
            continue

        PERF["template_checks"] += 1
        score = template_score(image, template)
        if score > best_score:
            best_layout = layout
            best_score = score

    visible = best_layout is not None and best_score >= threshold
    update_diagnostics(
        **{
            f"{field}_screen_detected": visible,
            f"{field}_layout": best_layout.get("name") if visible else None,
        }
    )
    return (best_layout if visible else None), best_score


def read_money_layout(field: str, layout: dict, sample_count: int = 1):
    value, confidence, candidates = read_stable_number(
        layout["value_region"],
        value_type=field,
        sample_count=sample_count,
        delay_seconds=float(CONFIG.get("ocr_sample_delay_seconds", 0.12))
        if sample_count > 1 else 0,
        debug_name=field if sample_count > 1 else None,
        stash_multiplier=int(CONFIG.get("stash_multiplier", 1_000_000)),
    )

    update_diagnostics(
        last_ocr_field=field,
        last_ocr_value=value,
        last_ocr_confidence=confidence,
        last_ocr_candidates=candidates,
        last_ocr_layout=layout.get("name", "Unknown"),
    )
    return value, confidence, candidates


def read_money(field: str) -> None:
    layout, _ = visible_money_layout(field)
    if layout is None:
        set_error(f"No calibrated {field} layout is currently visible.")
        return

    value, confidence, _ = read_money_layout(
        field,
        layout,
        sample_count=int(CONFIG.get("ocr_samples", 5)),
    )
    if value is None:
        return

    current = load_session().get(f"current_{field}")
    if current != value:
        set_money_value(field, value)
        print(
            f"[AUTO OCR] {field.title()} ({layout.get('name', 'Unknown')}): "
            f"{value:,} ({confidence:.0%})"
        )


def projector_watcher_loop() -> None:
    while True:
        try:
            capture_source(CONFIG)
            bounds = get_capture_bounds(CONFIG)
            update_diagnostics(
                projector_detected=True,
                capture_bounds=bounds,
                capture_backend=get_capture_backend(CONFIG),
                obs=get_obs_status(),
            )
        except Exception:
            update_diagnostics(
                projector_detected=False,
                capture_bounds=None,
                capture_backend=get_capture_backend(CONFIG),
                obs=get_obs_status(),
            )
        time.sleep(2.0)


def money_watcher_loop() -> None:
    idle_interval = float(CONFIG.get("money_idle_poll_interval_seconds", 2.0))
    active_interval = float(CONFIG.get("money_active_poll_interval_seconds", 0.55))
    last_seen = {"koen": None, "stash": None}
    stable_counts = {"koen": 0, "stash": 0}
    last_layout = {"koen": None, "stash": None}
    required = int(CONFIG.get("money_stable_required_reads", 3))

    while True:
        try:
            for field in ("koen", "stash"):
                layout, _ = visible_money_layout(field)
                if layout is None:
                    last_seen[field] = None
                    stable_counts[field] = 0
                    last_layout[field] = None
                    continue

                layout_name = layout.get("name", "Unknown")
                if last_layout[field] != layout_name:
                    last_seen[field] = None
                    stable_counts[field] = 0
                    last_layout[field] = layout_name

                PERF["ocr_runs"] += 1
                value, confidence, candidates = read_money_layout(
                    field,
                    layout,
                    sample_count=1,
                )

                if value is None:
                    last_seen[field] = None
                    stable_counts[field] = 0
                    continue

                if last_seen[field] == value:
                    stable_counts[field] += 1
                else:
                    last_seen[field] = value
                    stable_counts[field] = 1

                if stable_counts[field] >= required:
                    current = load_session().get(f"current_{field}")
                    if current != value:
                        set_money_value(field, value)
                        print(
                            f"[AUTO OCR] {field.title()} ({layout_name}): "
                            f"{value:,}"
                        )
                    stable_counts[field] = 0

        except Exception as exc:
            print(f"Money watcher error: {exc}")
            traceback.print_exc()

        diag = diagnostics_snapshot()
        any_visible = any(
            diag.get(f"{field}_screen_detected")
            for field in ("koen", "stash")
        )
        time.sleep(active_interval if any_visible else idle_interval)


def record_current_raid() -> bool:
    result, result_confidence, result_method, matched_keyword = classify_result()
    update_diagnostics(
        last_result_method=result_method,
        last_result_keyword=matched_keyword,
        last_result_confidence=result_confidence,
    )
    if result is None:
        set_error(
            f"Result screen found, but extracted/failed could not be classified. "
            f"Confidence: {result_confidence:.2f}"
        )
        return False

    PERF["ocr_runs"] += 1
    kills, kill_confidence, candidates = read_stable_number(
        CONFIG["regions"]["operator_kills"],
        value_type="kills",
        sample_count=int(CONFIG.get("ocr_samples", 5)),
        delay_seconds=float(CONFIG.get("ocr_sample_delay_seconds", 0.12)),
        debug_name="operator_kills",
    )

    if kills is None or not 0 <= kills <= 200:
        set_error(
            f"Could not confidently read operator kills. Candidates: {candidates}"
        )
        return False

    add_raid(
        result,
        kills,
        confidence={
            "result": round(result_confidence, 4),
            "result_method": result_method,
            "matched_keyword": matched_keyword,
            "operator_kills": round(kill_confidence, 4),
        },
    )
    raid_record = {
        "result": result,
        "operator_kills": kills,
        "method": result_method,
        "keyword": matched_keyword,
        "recorded_at": time.time(),
    }
    update_diagnostics(last_raid_recorded=raid_record)

    keyword_note = f", keyword={matched_keyword}" if matched_keyword else ""
    print(
        f"[RAID] {result}, {kills} operator kills, "
        f"method={result_method}{keyword_note}"
    )
    return True


def tracker_loop() -> None:
    global STATE, LAST_RESULT_TIME, RAID_FUTURE

    idle_poll = float(CONFIG.get("idle_poll_interval_seconds", 0.85))
    active_poll = float(CONFIG.get("active_poll_interval_seconds", 0.12))
    recorded_poll = float(CONFIG.get("recorded_poll_interval_seconds", 0.45))
    cooldown = float(CONFIG.get("result_cooldown_seconds", 8))

    while True:
        cycle_start = time.perf_counter()
        sleep_for = idle_poll
        try:
            visible, _ = result_screen_visible()
            now = time.monotonic()

            if STATE == ResultState.WAITING:
                sleep_for = active_poll if visible else idle_poll
                if visible and now - LAST_RESULT_TIME >= cooldown:
                    STATE = ResultState.READING
                    if RAID_FUTURE is None or RAID_FUTURE.done():
                        RAID_FUTURE = OCR_EXECUTOR.submit(record_current_raid)

            elif STATE == ResultState.READING:
                sleep_for = active_poll
                if RAID_FUTURE is not None and RAID_FUTURE.done():
                    success = bool(RAID_FUTURE.result())
                    RAID_FUTURE = None
                    if success:
                        LAST_RESULT_TIME = time.monotonic()
                        STATE = ResultState.RECORDED
                    else:
                        time.sleep(0.5)
                        RAID_FUTURE = OCR_EXECUTOR.submit(record_current_raid)

            elif STATE == ResultState.RECORDED:
                sleep_for = recorded_poll
                if not visible:
                    STATE = ResultState.WAITING

        except Exception as exc:
            message = f"Tracker loop error: {exc}"
            print(message)
            traceback.print_exc()
            set_error(message)
            sleep_for = 1.0

        cycle_ms = (time.perf_counter() - cycle_start) * 1000
        update_diagnostics(
            current_poll_seconds=sleep_for,
            last_cycle_ms=round(cycle_ms, 2),
        )
        time.sleep(sleep_for)


def register_hotkeys() -> None:
    hotkeys = CONFIG.get("hotkeys", {})
    keyboard.add_hotkey(hotkeys.get("add_red", "ctrl+shift+r"), lambda: change_reds(1))
    keyboard.add_hotkey(hotkeys.get("remove_red", "ctrl+shift+e"), lambda: change_reds(-1))
    keyboard.add_hotkey(hotkeys.get("undo_last_raid", "ctrl+shift+u"), undo_last_raid)


@app.get("/")
def overlay():
    return send_from_directory("overlay", "index.html")


@app.get("/control")
def control():
    return send_from_directory("control", "index.html")


@app.get("/diagnostics")
def diagnostics_page():
    return send_from_directory("diagnostics", "index.html")


@app.get("/api/session")
def api_session():
    return jsonify(totals())


@app.get("/api/diagnostics")
def api_diagnostics():
    data = diagnostics_snapshot()
    data["tracker_state"] = STATE.value
    data["session"] = {
        "name": load_session().get("session_name"),
        "started_at": load_session().get("started_at"),
    }
    return jsonify(data)


@app.post("/api/session/start")
def api_start_session():
    data = request.get_json(force=True)
    return jsonify(
        start_new_session(
            data.get("name", ""),
            int(data["starting_koen"]) if data.get("starting_koen") not in (None, "") else None,
            int(data["starting_stash"]) if data.get("starting_stash") not in (None, "") else None,
        )
    )


@app.post("/api/read/<field>")
def api_read(field: str):
    if field not in {"koen", "stash"}:
        return jsonify({"error": "Invalid field"}), 400
    threading.Thread(target=read_money, args=(field,), daemon=True).start()
    return jsonify({"ok": True})


@app.post("/api/value/<field>")
def api_set_value(field: str):
    if field not in {"koen", "stash"}:
        return jsonify({"error": "Invalid field"}), 400
    data = request.get_json(force=True)
    return jsonify(set_money_value(field, int(data["value"])))


@app.post("/api/reds/change")
def api_change_reds():
    data = request.get_json(force=True)
    return jsonify(change_reds(int(data.get("delta", 0))))


@app.post("/api/reds/set")
def api_set_reds():
    data = request.get_json(force=True)
    return jsonify(set_reds(int(data.get("value", 0))))


@app.post("/api/raid/manual")
def api_manual_raid():
    data = request.get_json(force=True)
    return jsonify(add_raid(data["result"], int(data["operator_kills"])))


@app.post("/api/raid/undo")
def api_undo_raid():
    return jsonify(undo_last_raid())


@app.put("/api/raid/<raid_id>")
def api_update_raid(raid_id: str):
    data = request.get_json(force=True)
    return jsonify(update_raid(raid_id, data["result"], int(data["operator_kills"])))


@app.delete("/api/raid/<raid_id>")
def api_delete_raid(raid_id: str):
    return jsonify(delete_raid(raid_id))


if __name__ == "__main__":
    register_hotkeys()
    threading.Thread(target=projector_watcher_loop, daemon=True).start()
    threading.Thread(target=performance_watcher_loop, daemon=True).start()
    threading.Thread(target=tracker_loop, daemon=True).start()
    threading.Thread(target=money_watcher_loop, daemon=True).start()
    print("Automatic Koen and stash capture is running.")
    print("Overlay: http://127.0.0.1:3030/")
    print("Control: http://127.0.0.1:3030/control")
    print("Diagnostics: http://127.0.0.1:3030/diagnostics")
    app.run(host="127.0.0.1", port=3030, debug=False, threaded=True)
