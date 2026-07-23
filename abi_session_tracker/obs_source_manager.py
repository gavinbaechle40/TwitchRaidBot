from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import hashlib
import json
import threading
import time
from typing import Any

try:
    import obsws_python as obs
except ImportError:
    obs = None

CONFIG_PATH = Path("config.json")
CONFIG_LOCK = threading.RLock()
STATUS_LOCK = threading.RLock()

_STATUS = {
    "connected": False,
    "state": "not_connected",
    "configured_name": None,
    "resolved_name": None,
    "input_kind": None,
    "identity_match": None,
    "last_connected_at": None,
    "last_frame_at": None,
    "last_frame_ms": None,
    "last_error": None,
    "reconnect_count": 0,
}


def _set_status(**changes: Any) -> None:
    with STATUS_LOCK:
        _STATUS.update(changes)


def source_status() -> dict:
    with STATUS_LOCK:
        return dict(_STATUS)


def _row_value(row: Any, *names: str) -> Any:
    if isinstance(row, dict):
        for name in names:
            if name in row:
                return row[name]
        return None
    for name in names:
        snake = "".join([f"_{c.lower()}" if c.isupper() else c for c in name]).lstrip("_")
        if hasattr(row, snake):
            return getattr(row, snake)
        if hasattr(row, name):
            return getattr(row, name)
    return None


def _response_value(response: Any, *names: str, default: Any = None) -> Any:
    if isinstance(response, dict):
        for name in names:
            if name in response:
                return response[name]
        return default
    for name in names:
        snake = "".join([f"_{c.lower()}" if c.isupper() else c for c in name]).lstrip("_")
        if hasattr(response, snake):
            return getattr(response, snake)
        if hasattr(response, name):
            return getattr(response, name)
    return default


def _stable_settings(value: Any) -> Any:
    """Remove settings that commonly change without identifying the device."""
    volatile = {
        "active", "showing", "width", "height", "fps", "buffering",
        "last_video_device_id", "res_type", "resolution", "frame_interval",
    }
    if isinstance(value, dict):
        return {
            str(k): _stable_settings(v)
            for k, v in sorted(value.items(), key=lambda item: str(item[0]))
            if str(k).lower() not in volatile and v not in (None, "")
        }
    if isinstance(value, list):
        return [_stable_settings(v) for v in value]
    return value


def _identity_values(settings: dict) -> dict:
    preferred = (
        "video_device_id", "device_id", "device", "capture_device_id",
        "input", "url", "path", "window", "monitor_id",
    )
    found: dict[str, Any] = {}

    def walk(node: Any, prefix: str = "") -> None:
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            name = str(key)
            path = f"{prefix}.{name}" if prefix else name
            lower = name.lower()
            if any(token == lower or token in lower for token in preferred):
                if value not in (None, "", [], {}):
                    found[path] = value
            if isinstance(value, dict):
                walk(value, path)

    walk(settings)
    return found


def build_identity(input_kind: str, settings: dict) -> dict:
    stable = _stable_settings(settings or {})
    values = _identity_values(settings or {})
    material = json.dumps(
        {"input_kind": input_kind, "identity_values": values, "stable_settings": stable},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return {
        "input_kind": input_kind,
        "identity_values": values,
        "settings_hash": hashlib.sha256(material.encode("utf-8")).hexdigest(),
    }


def identity_score(saved: dict, candidate: dict) -> int:
    if not saved or not candidate:
        return 0
    if saved.get("input_kind") != candidate.get("input_kind"):
        return 0
    score = 10
    saved_values = saved.get("identity_values") or {}
    candidate_values = candidate.get("identity_values") or {}
    if saved_values and saved_values == candidate_values:
        score += 100
    elif saved_values:
        for key, value in saved_values.items():
            if candidate_values.get(key) == value:
                score += 25
    if saved.get("settings_hash") == candidate.get("settings_hash"):
        score += 50
    return score


@dataclass
class InputInfo:
    name: str
    kind: str
    settings: dict
    identity: dict

    def public_dict(self) -> dict:
        data = asdict(self)
        # Settings can be very large and may contain URLs. The picker only needs identity details.
        data.pop("settings", None)
        return data


class ObsSourceManager:
    def __init__(self) -> None:
        self._client = None
        self._client_key = None
        self._resolved_name: str | None = None
        self._last_resolution_attempt = 0.0
        self._lock = threading.RLock()

    def reset(self) -> None:
        with self._lock:
            self._client = None
            self._client_key = None
            self._resolved_name = None
            _set_status(connected=False, state="reconnecting")

    def client(self, settings: dict):
        if obs is None:
            raise RuntimeError("obsws-python is not installed. Run SETUP_AND_RUN.bat again.")
        key = (
            settings.get("host", "127.0.0.1"),
            int(settings.get("port", 4455)),
            settings.get("password", ""),
            float(settings.get("timeout_seconds", 3.0)),
        )
        with self._lock:
            if self._client is None or self._client_key != key:
                _set_status(state="connecting", connected=False)
                self._client = obs.ReqClient(
                    host=key[0], port=key[1], password=key[2], timeout=key[3]
                )
                self._client_key = key
                _set_status(
                    connected=True,
                    state="connected",
                    last_connected_at=time.time(),
                    last_error=None,
                )
            return self._client

    def list_inputs(self, settings: dict) -> list[InputInfo]:
        client = self.client(settings)
        response = client.get_input_list()
        rows = _response_value(response, "inputs", default=[]) or []
        inputs: list[InputInfo] = []
        for row in rows:
            name = _row_value(row, "inputName")
            kind = _row_value(row, "inputKind") or "unknown"
            if not name:
                continue
            try:
                detail = client.get_input_settings(name)
                input_settings = _response_value(detail, "inputSettings", default={}) or {}
                returned_kind = _response_value(detail, "inputKind", default=kind) or kind
            except Exception:
                input_settings = {}
                returned_kind = kind
            inputs.append(
                InputInfo(
                    name=str(name),
                    kind=str(returned_kind),
                    settings=input_settings,
                    identity=build_identity(str(returned_kind), input_settings),
                )
            )
        return inputs

    def _save_resolved_name(self, config: dict, new_name: str) -> None:
        obs_settings = config.setdefault("capture_source", {}).setdefault("obs_websocket", {})
        if obs_settings.get("source_name") == new_name:
            return
        obs_settings["source_name"] = new_name
        with CONFIG_LOCK:
            CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")

    def resolve_source(self, config: dict, force_scan: bool = False) -> str:
        settings = config.get("capture_source", {}).get("obs_websocket", {})
        configured_name = settings.get("source_name")
        saved_identity = settings.get("source_identity") or {}
        _set_status(configured_name=configured_name)

        with self._lock:
            if self._resolved_name and not force_scan:
                return self._resolved_name

        now = time.monotonic()
        retry_seconds = float(settings.get("source_rescan_seconds", 5.0))
        if not force_scan and now - self._last_resolution_attempt < retry_seconds:
            if configured_name:
                return configured_name
        self._last_resolution_attempt = now

        inputs = self.list_inputs(settings)
        by_name = {item.name: item for item in inputs}
        if configured_name in by_name:
            match = by_name[configured_name]
            with self._lock:
                self._resolved_name = match.name
            _set_status(
                resolved_name=match.name,
                input_kind=match.kind,
                identity_match="name",
                state="source_ready",
            )
            return match.name

        ranked = sorted(
            ((identity_score(saved_identity, item.identity), item) for item in inputs),
            key=lambda pair: pair[0],
            reverse=True,
        )
        minimum = int(settings.get("identity_match_min_score", 60))
        if ranked and ranked[0][0] >= minimum:
            best_score, best = ranked[0]
            tied = [item for score, item in ranked if score == best_score]
            if len(tied) == 1:
                self._save_resolved_name(config, best.name)
                with self._lock:
                    self._resolved_name = best.name
                _set_status(
                    configured_name=best.name,
                    resolved_name=best.name,
                    input_kind=best.kind,
                    identity_match=f"fingerprint:{best_score}",
                    state="source_recovered",
                )
                return best.name

        available = ", ".join(item.name for item in inputs) or "none"
        raise RuntimeError(
            f"The saved OBS capture input could not be found. Available inputs: {available}. "
            "Run CONFIGURE_OBS_SOURCE.bat to choose it again."
        )

    def mark_frame(self, elapsed_ms: float, source_name: str) -> None:
        _set_status(
            connected=True,
            state="capturing",
            resolved_name=source_name,
            last_frame_at=time.time(),
            last_frame_ms=round(elapsed_ms, 1),
            last_error=None,
        )

    def mark_error(self, exc: Exception) -> None:
        with STATUS_LOCK:
            reconnects = int(_STATUS.get("reconnect_count", 0)) + 1
        _set_status(
            connected=False,
            state="waiting_for_obs",
            last_error=str(exc),
            reconnect_count=reconnects,
        )
        self.reset()


MANAGER = ObsSourceManager()
