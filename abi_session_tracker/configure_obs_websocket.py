from __future__ import annotations

from pathlib import Path
import base64
import getpass
import json
import shutil
import sys

import cv2
import numpy as np
import obsws_python as obs

CONFIG_PATH = Path("config.json")
EXAMPLE_PATH = Path("config.example.json")
PREVIEW_PATH = Path("debug/obs_websocket_test.jpg")


def ensure_config() -> dict:
    if not CONFIG_PATH.exists():
        shutil.copy(EXAMPLE_PATH, CONFIG_PATH)
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(config: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def decode_image(image_data: str):
    encoded = image_data.split(",", 1)[-1]
    raw = base64.b64decode(encoded)
    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("OBS returned an unreadable screenshot.")
    return image


def response_names(response) -> list[str]:
    values = []
    for attr in ("inputs", "scenes"):
        rows = getattr(response, attr, None) or []
        for row in rows:
            if isinstance(row, dict):
                name = row.get("inputName") or row.get("sceneName") or row.get("sourceName")
            else:
                name = getattr(row, "input_name", None) or getattr(row, "scene_name", None)
            if name and name not in values:
                values.append(name)
    return values


def main() -> int:
    config = ensure_config()
    source = config.setdefault("capture_source", {})
    settings = source.setdefault("obs_websocket", {})

    print("\nOBS WEBSOCKET CONFIGURATION")
    print("In OBS, open Tools > WebSocket Server Settings.")
    print("Enable the WebSocket server and note the port and password.\n")

    host = input(f"OBS host [{settings.get('host', '127.0.0.1')}]: ").strip() or settings.get("host", "127.0.0.1")
    port_text = input(f"OBS port [{settings.get('port', 4455)}]: ").strip()
    port = int(port_text or settings.get("port", 4455))
    current_password = settings.get("password", "")
    password = getpass.getpass("OBS WebSocket password (press ENTER to keep current/blank): ")
    if not password:
        password = current_password

    print("\nConnecting to OBS...")
    client = obs.ReqClient(host=host, port=port, password=password, timeout=4)

    names: list[str] = []
    try:
        names.extend(response_names(client.get_input_list()))
    except Exception:
        pass
    try:
        names.extend(name for name in response_names(client.get_scene_list()) if name not in names)
    except Exception:
        pass

    if names:
        print("\nOBS sources/scenes found:")
        for index, name in enumerate(names, start=1):
            print(f"  {index}. {name}")
    else:
        print("\nConnected, but OBS did not return a source list.")

    default_source = settings.get("source_name", "ABI OCR Feed")
    chosen = input(f"\nExact Elgato source or clean OCR scene name [{default_source}]: ").strip() or default_source

    width = int(settings.get("image_width", 1920))
    height = int(settings.get("image_height", 1080))
    print(f"Testing screenshot from '{chosen}'...")
    result = client.get_source_screenshot(chosen, "jpg", width, height, 80)
    frame = decode_image(result.image_data)

    PREVIEW_PATH.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(PREVIEW_PATH), frame)

    cv2.namedWindow("OBS WebSocket Test - press any key to accept", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("OBS WebSocket Test - press any key to accept", 1280, 720)
    cv2.imshow("OBS WebSocket Test - press any key to accept", frame)
    print("A preview window is open. Confirm it shows clean ABI gameplay only.")
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    answer = input("Use this OBS source? [Y/n]: ").strip().lower()
    if answer in {"n", "no"}:
        print("Configuration not saved. Run this tool again and enter another source name.")
        return 2

    source["mode"] = "obs_websocket"
    source["fallback_to_projector"] = False
    settings.update({
        "host": host,
        "port": port,
        "password": password,
        "source_name": chosen,
        "image_width": width,
        "image_height": height,
        "compression_quality": 80,
        "timeout_seconds": 3.0,
    })
    save_config(config)
    print(f"\nOBS WebSocket configured successfully. Test frame saved to {PREVIEW_PATH}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"\nOBS WebSocket setup failed: {exc}")
        print("Confirm OBS is open, the WebSocket server is enabled, and the password/source name are correct.")
        raise SystemExit(1)
