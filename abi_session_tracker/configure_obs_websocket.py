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

from obs_source_manager import ObsSourceManager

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


def main() -> int:
    config = ensure_config()
    source = config.setdefault("capture_source", {})
    settings = source.setdefault("obs_websocket", {})

    print("\nABI TRACKER 2.0 - OBS SOURCE PICKER")
    print("Open OBS and enable Tools > WebSocket Server Settings.")
    print("OBS Studio 28 and newer include WebSocket support.\n")

    host = input(f"OBS host [{settings.get('host', '127.0.0.1')}]: ").strip() or settings.get("host", "127.0.0.1")
    port_text = input(f"OBS port [{settings.get('port', 4455)}]: ").strip()
    port = int(port_text or settings.get("port", 4455))
    current_password = settings.get("password", "")
    password = getpass.getpass("OBS WebSocket password (ENTER keeps current/blank): ")
    if not password:
        password = current_password

    connection = dict(settings)
    connection.update({"host": host, "port": port, "password": password, "timeout_seconds": 4.0})
    manager = ObsSourceManager()
    print("\nConnecting to OBS and discovering inputs...")
    inputs = manager.list_inputs(connection)
    if not inputs:
        raise RuntimeError("OBS returned no input sources.")

    print("\nChoose the Elgato/game video input. Scene changes will not affect this input:")
    for index, item in enumerate(inputs, 1):
        identity = item.identity.get("identity_values") or {}
        identity_note = next(iter(identity.values()), "")
        note = f" | device: {identity_note}" if identity_note else ""
        print(f"  {index}. {item.name} [{item.kind}]{note}")

    while True:
        choice = input("\nInput number: ").strip()
        try:
            selected = inputs[int(choice) - 1]
            break
        except (ValueError, IndexError):
            print("Enter one of the displayed numbers.")

    width = int(settings.get("image_width", 1920))
    height = int(settings.get("image_height", 1080))
    quality = int(settings.get("compression_quality", 80))

    client = obs.ReqClient(host=host, port=port, password=password, timeout=4)
    print(f"Testing direct screenshot from '{selected.name}'...")
    response = client.get_source_screenshot(selected.name, "jpg", width, height, quality)
    frame = decode_image(response.image_data)
    PREVIEW_PATH.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(PREVIEW_PATH), frame)

    cv2.namedWindow("ABI Tracker 2.0 OBS Preview - press any key", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("ABI Tracker 2.0 OBS Preview - press any key", 1280, 720)
    cv2.imshow("ABI Tracker 2.0 OBS Preview - press any key", frame)
    print("Confirm the preview shows the clean gaming-PC feed, then press any key in the preview.")
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    answer = input("Use this source? [Y/n]: ").strip().lower()
    if answer in {"n", "no"}:
        print("Nothing saved. Run this picker again.")
        return 2

    source["mode"] = "obs_websocket"
    source["fallback_to_projector"] = False
    settings.update({
        "host": host,
        "port": port,
        "password": password,
        "source_name": selected.name,
        "source_identity": selected.identity,
        "image_width": width,
        "image_height": height,
        "compression_quality": quality,
        "timeout_seconds": 3.0,
        "source_rescan_seconds": 5.0,
        "identity_match_min_score": 60,
        "wait_for_obs": True,
        "wait_retry_seconds": 2.0,
    })
    save_config(config)
    print("\nOBS input saved with a persistent device fingerprint.")
    print("You may rename the OBS input or change scenes without recalibrating.")
    print(f"Preview saved to {PREVIEW_PATH}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"\nOBS setup failed: {exc}")
        raise SystemExit(1)
