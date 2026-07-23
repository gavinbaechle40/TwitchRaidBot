from __future__ import annotations
import cv2
from capture import capture_source, get_capture_backend, load_config

config = load_config()
frame = capture_source(config, use_cache=False)
print(f"Capture backend: {get_capture_backend(config)}")
print(f"Frame size: {frame.shape[1]}x{frame.shape[0]}")
cv2.namedWindow("OBS WebSocket Capture Test - press any key", cv2.WINDOW_NORMAL)
cv2.resizeWindow("OBS WebSocket Capture Test - press any key", 1280, 720)
cv2.imshow("OBS WebSocket Capture Test - press any key", frame)
cv2.waitKey(0)
cv2.destroyAllWindows()
