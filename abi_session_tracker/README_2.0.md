# ABI Session Tracker 2.0

This edition captures the clean gaming-PC/Elgato input directly through OBS WebSocket. It does not require an OBS projector.

## What 2.0 adds

- Numbered OBS input picker; no manual source-name typing.
- Persistent device fingerprint based on the OBS input kind and stable device settings.
- Automatic recovery when the OBS input is renamed.
- Scene-independent capture: Gameplay, BRB, Starting Soon, camera, and rave scene changes do not alter OCR.
- Automatic OBS reconnection after OBS restarts or the capture device temporarily disconnects.
- Live diagnostics at `http://127.0.0.1:3030/diagnostics`.
- Existing OCR, overlay, session totals, multi-layout calibration, and hotkeys remain intact.

## First-time setup

1. Extract the ZIP to a normal folder. Do not run it from inside the ZIP.
2. Open OBS.
3. In OBS, open **Tools → WebSocket Server Settings**.
4. Enable the WebSocket server and keep authentication enabled.
5. Double-click `SETUP_AND_RUN.bat`.
6. The installer checks or installs Python 3.11 and Tesseract, creates `.venv`, and installs requirements.
7. The OBS picker lists the available OBS inputs. Select the Elgato/video-capture input showing the gaming PC.
8. Confirm the clean preview.
9. Complete calibration when prompted.
10. The tracker starts automatically.

OBS WebSocket is included in OBS Studio 28 and newer.

## Daily use

1. Open OBS.
2. Double-click `RUN_TRACKER.bat` or `SETUP_AND_RUN.bat`.
3. Open the control page at `http://127.0.0.1:3030/control`.
4. Start your session.

The tracker can also be started before OBS. It will continue retrying until OBS becomes available.

## Scene changes

Scene changes do not affect tracking because the tracker requests a screenshot of the selected input itself, rather than OBS Program output.

The selected input does not have to appear in every scene. It must continue to exist in the active OBS scene collection.

## Renaming the Elgato input

Renaming the selected OBS input normally requires no action. When the old name fails, 2.0 scans the current input list, compares stable input/device identity information, updates `config.json`, and resumes capture.

Run `CONFIGURE_OBS_SOURCE.bat` only when:

- The selected input was deleted and recreated with different device settings.
- The Elgato was replaced by another capture device.
- You switch to a different OBS scene collection that does not contain the selected input.
- More than one input has an indistinguishable device fingerprint.

## Recalibration

Run:

```text
SETUP_AND_RUN.bat --recalibrate
```

Recalibrate after changing:

- Gaming-PC output resolution.
- ABI interface scale.
- OBS input resolution or crop/filter configuration.
- The ABI screens used for money/result detection.

Renaming the input or changing scenes does not require recalibration.

## Diagnostics

Open:

```text
http://127.0.0.1:3030/diagnostics
```

It shows:

- OBS connection state.
- Configured and resolved input.
- Whether recovery used the name or persistent fingerprint.
- Last successful frame time and screenshot latency.
- Capture backend.
- Tracker state.
- CPU and memory.
- OCR run and unchanged-frame skip counts.
- Last OBS/capture error.

## Useful launchers

- `SETUP_AND_RUN.bat` — full setup check, calibration when needed, then tracker.
- `RUN_TRACKER.bat` — normal daily start.
- `CONFIGURE_OBS_SOURCE.bat` — pick or replace the OBS capture input.
- `CHECK_OBS_WEBSOCKET.bat` — preview the current direct capture.
- `install_startup.bat` — launch tracker at Windows sign-in.
- `remove_startup.bat` — remove Windows sign-in launch.

## Recovery behavior

When OBS is closed or restarted, OCR loops temporarily report that capture is unavailable. The tracker keeps running and retries. Once OBS and the saved input are available, capture resumes without resetting the current session.

If an input rename is detected, the new name is saved automatically to `config.json`.

## Security

The OBS WebSocket password is stored locally in `config.json` because the tracker must authenticate automatically. Keep the project folder private and do not upload your configured `config.json` publicly. `config.example.json` contains no password.
