from __future__ import annotations

from pathlib import Path
import json
import shutil

import cv2

from capture import capture_source


CONFIG_PATH = Path("config.json")
EXAMPLE_PATH = Path("config.example.json")
TEMPLATE_DIR = Path("templates")


def ensure_config() -> dict:
    if not CONFIG_PATH.exists():
        shutil.copy(EXAMPLE_PATH, CONFIG_PATH)
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def choose_region(frame, title: str) -> dict[str, int]:
    print(f"\nSelect: {title}")
    print("Drag the box, then press ENTER or SPACE. Press C to cancel.")
    x, y, width, height = cv2.selectROI(
        title, frame, showCrosshair=True, fromCenter=False
    )
    cv2.destroyAllWindows()

    if width <= 0 or height <= 0:
        raise RuntimeError(f"No region selected for {title}")

    return {
        "left": int(x),
        "top": int(y),
        "width": int(width),
        "height": int(height),
    }


def crop_from_region(frame, region: dict[str, int]):
    x = region["left"]
    y = region["top"]
    w = region["width"]
    h = region["height"]
    return frame[y:y+h, x:x+w]


def save_template(frame, name: str, title: str) -> str:
    region = choose_region(frame, title)
    image = crop_from_region(frame, region)
    TEMPLATE_DIR.mkdir(exist_ok=True)
    path = TEMPLATE_DIR / name
    cv2.imwrite(str(path), image)
    print(f"Saved {path}")
    return str(path).replace("\\", "/")


def pause(message: str) -> None:
    input(f"\n{message}\nPress ENTER when the screen is ready...")


def yes_no(message: str, default: bool = False) -> bool:
    suffix = " [Y/n]: " if default else " [y/N]: "
    answer = input(message + suffix).strip().lower()
    if not answer:
        return default
    return answer in {"y", "yes"}


def calibrate_money_layout(config: dict, field: str, layout_number: int) -> None:
    display = "Koen" if field == "koen" else "stash"
    default_name = f"{display} Layout {layout_number}"
    name = input(
        f"Name this {display} screen layout [{default_name}]: "
    ).strip() or default_name

    pause(
        f"Open the ABI screen named '{name}' where the {display} value is visible."
    )
    frame = capture_source(config, use_cache=False)

    value_title = (
        "Select only the Koen number"
        if field == "koen"
        else "Select only the stash value"
    )
    value_region = choose_region(frame, value_title)
    anchor_region = choose_region(
        frame,
        f"Select a nearby stable {display} label or icon unique to this screen",
    )

    anchor = crop_from_region(frame, anchor_region)
    TEMPLATE_DIR.mkdir(exist_ok=True)
    safe_name = "".join(
        char.lower() if char.isalnum() else "_"
        for char in name
    ).strip("_")
    template_path = TEMPLATE_DIR / f"{field}_anchor_{safe_name}.png"
    cv2.imwrite(str(template_path), anchor)

    config.setdefault("money_layouts", {}).setdefault(field, []).append(
        {
            "name": name,
            "enabled": True,
            "value_region": value_region,
            "anchor_region": anchor_region,
            "anchor_template": str(template_path).replace("\\", "/"),
        }
    )
    print(f"Added {display} layout: {name}")


def main() -> None:
    config = ensure_config()

    pause("Open ABI on a post-raid results screen.")
    frame = capture_source(config, use_cache=False)

    config["regions"]["result_status"] = choose_region(
        frame, "Select the result status area"
    )
    config["regions"]["operator_kills"] = choose_region(
        frame, "Select only the operator-kill number"
    )

    save_template(
        frame,
        "results_header.png",
        "Select a stable result-screen header or icon",
    )
    save_template(
        frame,
        "extracted.png",
        "Select the extracted/success text or icon",
    )

    pause("Open a failed, eliminated, or MIA post-raid result screen.")
    failed_frame = capture_source(config, use_cache=False)
    save_template(
        failed_frame,
        "failed.png",
        "Select the failed/eliminated/MIA text or icon",
    )

    config["money_layouts"] = {"koen": [], "stash": []}

    print("\nKOEN SCREEN CALIBRATION")
    print("Add every ABI screen where you want Koen to update automatically.")
    calibrate_money_layout(config, "koen", 1)
    count = 2
    while yes_no("Add another Koen screen layout?"):
        calibrate_money_layout(config, "koen", count)
        count += 1

    print("\nSTASH SCREEN CALIBRATION")
    print("Add every ABI screen where you want stash to update automatically.")
    calibrate_money_layout(config, "stash", 1)
    count = 2
    while yes_no("Add another stash screen layout?"):
        calibrate_money_layout(config, "stash", count)
        count += 1

    # Preserve the first layout in legacy fields for compatibility.
    first_koen = config["money_layouts"]["koen"][0]
    first_stash = config["money_layouts"]["stash"][0]
    config["regions"]["koen_value"] = first_koen["value_region"]
    config["regions"]["koen_anchor"] = first_koen["anchor_region"]
    config["regions"]["stash_value"] = first_stash["value_region"]
    config["regions"]["stash_anchor"] = first_stash["anchor_region"]
    config["templates"]["koen_anchor"] = first_koen["anchor_template"]
    config["templates"]["stash_anchor"] = first_stash["anchor_template"]

    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print("\nCalibration complete. config.json has been saved.")
    print("You do not need to recalibrate daily.")
    print("Recalibrate only after changing ABI resolution, UI scale, OBS canvas,")
    print("projector/source size, or when ABI changes the relevant screen layout.")


if __name__ == "__main__":
    main()
