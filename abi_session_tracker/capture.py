from __future__ import annotations

from pathlib import Path
import base64
import json
import threading
import time

import cv2
import mss
import numpy as np

try:
    import win32gui
except ImportError:
    win32gui = None

from obs_source_manager import MANAGER, source_status

_CONFIG_CACHE: dict | None = None
_CONFIG_MTIME: float | None = None
_FRAME_LOCK = threading.RLock()
_FRAME_CACHE: np.ndarray | None = None
_FRAME_CACHE_TIME = 0.0
_LAST_BACKEND = "unknown"


def load_config(path: str = "config.json") -> dict:
    global _CONFIG_CACHE, _CONFIG_MTIME
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(
            "config.json is missing. Run SETUP_AND_RUN.bat first."
        )
    modified = config_path.stat().st_mtime
    if _CONFIG_CACHE is None or _CONFIG_MTIME != modified:
        _CONFIG_CACHE = json.loads(config_path.read_text(encoding="utf-8"))
        _CONFIG_MTIME = modified
    return _CONFIG_CACHE


def _find_window(title_contains: str) -> int | None:
    if win32gui is None:
        return None
    matches: list[int] = []
    needle = title_contains.lower()

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd)
        if needle in title.lower():
            matches.append(hwnd)

    win32gui.EnumWindows(callback, None)
    return matches[0] if matches else None


def _window_client_bounds(hwnd: int) -> dict[str, int]:
    left_top = win32gui.ClientToScreen(hwnd, (0, 0))
    client = win32gui.GetClientRect(hwnd)
    width = client[2] - client[0]
    height = client[3] - client[1]
    if width <= 0 or height <= 0:
        raise RuntimeError("OBS Projector window has no visible client area.")
    return {"left": int(left_top[0]), "top": int(left_top[1]), "width": int(width), "height": int(height)}


def _obs_settings(config: dict) -> dict:
    return config.get("capture_source", {}).get("obs_websocket", {})


def _decode_obs_image(image_data: str) -> np.ndarray:
    encoded = image_data.split(",", 1)[-1]
    raw = base64.b64decode(encoded)
    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("OBS returned an unreadable screenshot.")
    return image


def _capture_obs_source(config: dict) -> np.ndarray:
    settings = _obs_settings(config)
    width = int(settings.get("image_width", 1920))
    height = int(settings.get("image_height", 1080))
    quality = int(settings.get("compression_quality", 80))
    started = time.perf_counter()

    try:
        client = MANAGER.client(settings)
        source_name = MANAGER.resolve_source(config)
        response = client.get_source_screenshot(source_name, "jpg", width, height, quality)
    except Exception as first_error:
        # The input may have been renamed, recreated, or OBS may have restarted.
        MANAGER.mark_error(first_error)
        try:
            client = MANAGER.client(settings)
            source_name = MANAGER.resolve_source(config, force_scan=True)
            response = client.get_source_screenshot(source_name, "jpg", width, height, quality)
        except Exception as second_error:
            MANAGER.mark_error(second_error)
            raise RuntimeError(
                "Waiting for OBS or the configured capture device. Open OBS and verify "
                "Tools > WebSocket Server Settings. If the Elgato input was replaced, "
                "run CONFIGURE_OBS_SOURCE.bat. "
                f"Details: {second_error}"
            ) from second_error

    image = _decode_obs_image(response.image_data)
    MANAGER.mark_frame((time.perf_counter() - started) * 1000, source_name)
    return image


def _screen_capture_bounds(config: dict) -> dict[str, int]:
    source = config.get("capture_source", {})
    mode = source.get("mode", "obs_websocket")
    if mode == "obs_projector":
        hwnd = _find_window(source.get("window_title_contains", "Projector"))
        if hwnd is not None:
            return _window_client_bounds(hwnd)
    monitor_number = int(source.get("fallback_monitor", config.get("monitor", 1)))
    with mss.mss() as screen_capture:
        monitors = screen_capture.monitors
        if monitor_number >= len(monitors):
            raise ValueError(f"Monitor {monitor_number} unavailable. Available indexes: 1-{len(monitors)-1}")
        monitor = monitors[monitor_number]
    return {"left": int(monitor["left"]), "top": int(monitor["top"]), "width": int(monitor["width"]), "height": int(monitor["height"])}


def get_capture_backend(config: dict | None = None) -> str:
    if _LAST_BACKEND != "unknown":
        return _LAST_BACKEND
    return (config or load_config()).get("capture_source", {}).get("mode", "obs_websocket")


def get_obs_status() -> dict:
    return source_status()


def get_capture_bounds(config: dict | None = None) -> dict[str, int]:
    config = config or load_config()
    source = config.get("capture_source", {})
    if source.get("mode", "obs_websocket") == "obs_websocket":
        settings = _obs_settings(config)
        return {"left": 0, "top": 0, "width": int(settings.get("image_width", 1920)), "height": int(settings.get("image_height", 1080))}
    return _screen_capture_bounds(config)


def capture_source(config: dict | None = None, use_cache: bool = True) -> np.ndarray:
    global _FRAME_CACHE, _FRAME_CACHE_TIME, _LAST_BACKEND
    config = config or load_config()
    source = config.get("capture_source", {})
    mode = source.get("mode", "obs_websocket")
    cache_ms = float(source.get("frame_cache_ms", 120.0))
    now = time.monotonic()

    with _FRAME_LOCK:
        if use_cache and _FRAME_CACHE is not None and (now - _FRAME_CACHE_TIME) * 1000 < cache_ms:
            return _FRAME_CACHE.copy()

    if mode == "obs_websocket":
        frame = _capture_obs_source(config)
        _LAST_BACKEND = "obs_websocket"
    else:
        bounds = _screen_capture_bounds(config)
        with mss.mss() as screen_capture:
            shot = screen_capture.grab(bounds)
        frame = cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)
        _LAST_BACKEND = "obs_projector" if mode == "obs_projector" else "monitor"

    with _FRAME_LOCK:
        _FRAME_CACHE = frame
        _FRAME_CACHE_TIME = now
    return frame.copy()


def capture_monitor(monitor_number: int = 1) -> np.ndarray:
    config = dict(load_config())
    source = dict(config.get("capture_source", {}))
    source["mode"] = "monitor"
    source["fallback_monitor"] = monitor_number
    config["capture_source"] = source
    return capture_source(config, use_cache=False)


def capture_region(region: dict[str, int]) -> np.ndarray:
    required = {"left", "top", "width", "height"}
    if not region or not required.issubset(region):
        raise ValueError(f"Invalid capture region: {region}")
    config = load_config()
    mode = config.get("capture_source", {}).get("mode", "obs_websocket")
    if mode == "obs_websocket":
        frame = capture_source(config)
        left = max(0, int(region["left"]))
        top = max(0, int(region["top"]))
        right = min(frame.shape[1], left + int(region["width"]))
        bottom = min(frame.shape[0], top + int(region["height"]))
        crop = frame[top:bottom, left:right]
        if crop.size == 0:
            raise ValueError(f"Region is outside OBS screenshot bounds: {region}")
        return crop.copy()

    bounds = _screen_capture_bounds(config)
    absolute = {
        "left": bounds["left"] + int(region["left"]),
        "top": bounds["top"] + int(region["top"]),
        "width": int(region["width"]),
        "height": int(region["height"]),
    }
    with mss.mss() as screen_capture:
        shot = screen_capture.grab(absolute)
    return cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)
