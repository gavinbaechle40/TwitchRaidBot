from __future__ import annotations

import cv2

from capture import capture_source, get_capture_bounds, load_config


def main() -> None:
    config = load_config()
    bounds = get_capture_bounds(config)
    print("Capture source found:")
    print(bounds)
    print()
    print("A preview window will open. It should show only the OBS projector feed.")
    print("Press any key inside the preview to close it.")

    image = capture_source(config)
    preview = image.copy()

    max_width = 1280
    if preview.shape[1] > max_width:
        scale = max_width / preview.shape[1]
        preview = cv2.resize(
            preview,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_AREA,
        )

    cv2.imshow("ABI Tracker - OBS Projector Preview", preview)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
