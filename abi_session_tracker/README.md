# ABI Session Tracker 2.0

**Start here:** see `README_2.0.md` for the OBS WebSocket input picker, persistent input recovery, automatic reconnect, diagnostics, and current setup steps.

# ABI Session Tracker — OBS WebSocket Edition

This version captures clean Arena Breakout: Infinite frames directly from OBS through the built-in OBS WebSocket server. **An OBS projector is not required.**

## First-time setup

1. In OBS, create or identify a clean source containing only the Elgato game feed. The source may be named something such as `Elgato`, `Game Capture`, or `ABI OCR Feed`.
2. In OBS, open **Tools > WebSocket Server Settings**.
3. Enable the WebSocket server.
4. Keep the default port `4455` unless you intentionally changed it.
5. Note the WebSocket password.
6. Double-click `SETUP_AND_RUN.bat`.
7. The installer checks Python 3.11, Tesseract OCR, and Python packages.
8. The OBS setup tool asks for the host, port, password, and exact OBS source name.
9. It requests a test screenshot directly from OBS and opens a preview.
10. Confirm the preview shows clean ABI gameplay only.
11. Calibration starts using that same OBS source.
12. After calibration, the tracker launches automatically.

## OBS source requirements

The selected source should contain:

- The Elgato game feed
- The full ABI image at the normal 16:9 resolution

It should not contain:

- Webcam
- Alerts
- Chat
- Stream overlay
- The ABI tracker browser source

The source does not need to be visible in the active stream scene. OBS must remain open, but it may be minimized.

## Daily use

1. Open OBS.
2. Make sure the Elgato source is active and receiving video.
3. Launch `RUN_TRACKER.bat`.
4. Open `http://127.0.0.1:3030/control` for the control panel.
5. Add `http://127.0.0.1:3030/` as the OBS Browser Source for the thin overlay.

No projector window needs to be opened or positioned.

## Reconfigure OBS WebSocket

Run:

```text
CONFIGURE_OBS_WEBSOCKET.bat
```

or:

```text
SETUP_AND_RUN.bat --reconfigure-obs
```

Use this after changing the OBS WebSocket password, port, Elgato source name, or OBS installation.

## Test capture

Run:

```text
CHECK_OBS_WEBSOCKET.bat
```

A preview should show the exact clean frame being sent to OCR.

## Recalibration

Run:

```text
SETUP_AND_RUN.bat --recalibrate
```

Recalibrate after changing the ABI resolution, ABI UI scale, or the geometry/crop of the selected OBS source. Moving or minimizing OBS does not require recalibration.

## Capture fallback

This edition defaults to strict OBS WebSocket capture. Projector fallback is disabled so configuration problems are shown clearly instead of silently reading the wrong monitor.

---

# ABI Session Tracker — Beginner Setup Guide

This program tracks your Arena Breakout: Infinite stream session from a two-PC setup.

It runs on the **streaming PC**, reads the game video coming through your **Elgato capture card**, and displays a live stats overlay in OBS.

It tracks:

- Total raids
- Successful extractions
- Extraction rate
- Operator kills
- Koen change during the current session
- Stash change during the current session
- Reds, entered manually
- Raid history with manual corrections

It does not read game memory, inject code, inspect network traffic, or control the game. It only examines the video pixels already visible through the Elgato feed.

---

# 1. How the setup works

Your gaming PC sends ABI to the Elgato through HDMI.

```text
Gaming PC
    ↓ HDMI
Elgato capture card
    ↓ USB / PCIe
Streaming PC
    ↓
OBS + ABI Session Tracker
```

The tracker reads a clean OBS projector containing only the Elgato gameplay.

Your viewers see your regular stream scene containing:

```text
Elgato gameplay
ABI Tracker browser overlay
Camera
Alerts
Chat or other stream elements
```

The clean OCR projector and the live viewer overlay are separate.

---

# 2. What you need

On the streaming PC:

- Windows 10 or Windows 11
- OBS Studio
- Your Elgato already working in OBS
- Python 3.11 or newer
- Tesseract OCR
- This ABI Session Tracker folder

The tracker and OBS must run on the same streaming PC.

---

# 3. Install Python

1. Download and install Python 3.11 or newer.
2. During installation, check:

```text
Add Python to PATH
```

3. Finish the installation.
4. Restart the streaming PC if Windows does not recognize Python immediately.

To test Python:

1. Press `Windows Key + R`.
2. Type:

```text
cmd
```

3. Press Enter.
4. Type:

```text
python --version
```

You should see a Python version number.

---

# 4. Install Tesseract OCR

Install Tesseract OCR for Windows.

The default location expected by the tracker is:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

After installing, confirm that file exists.

If you installed Tesseract somewhere else:

1. Open `config.json` with Notepad.
2. Find:

```json
"tesseract_path": "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
```

3. Replace it with the correct path.
4. Keep two backslashes between Windows folders.

---

# 5. Extract and install the tracker

1. Right-click the downloaded ZIP.
2. Select `Extract All`.
3. Place the extracted folder somewhere permanent, such as:

```text
C:\ABITracker
```

Do not run it directly from inside the ZIP.

Inside the extracted folder, double-click:

```text
setup.bat
```

A command window will install the Python packages.

Do not close it until setup completes.

If Windows asks whether Python may access the network, allow access on private networks. The tracker only hosts a local page on your streaming PC.

---

# 6. Create the clean Elgato OCR feed in OBS

1. Open OBS on the streaming PC.
2. Create a new scene.
3. Name it:

```text
ABI OCR Feed
```

4. Add your existing Elgato video capture source to this scene.
5. Make the Elgato source fill the entire OBS canvas.
6. Do not add your camera.
7. Do not add alerts.
8. Do not add chat.
9. Do not add the ABI Tracker browser source.

This scene must contain only the clean game feed.

---

# 7. Open the OBS projector

While the `ABI OCR Feed` scene is selected:

1. Right-click the Elgato source in the Sources panel.
2. Select:

```text
Windowed Projector (Source)
```

3. A new window will open showing the Elgato gameplay.
4. Leave this window open whenever the tracker is running.

The projector may sit behind OBS or on another monitor.

Do not minimize it. A minimized projector may stop rendering and prevent the tracker from reading it.

It is best to leave the projector at the same size used during calibration.

---

# 8. Test the projector capture

Double-click:

```text
check_projector.bat
```

A preview should appear.

The preview should show:

```text
ABI gameplay only
```

It should not show:

- OBS controls
- Your webcam
- Alerts
- Chat
- Desktop notifications
- The ABI stats overlay

Press any key inside the preview window to close it.

If it captures the wrong projector:

1. Close every OBS projector window.
2. Reopen only the Elgato `Windowed Projector (Source)`.
3. Run `check_projector.bat` again.

---

# 9. Calibrate the tracker

Calibration tells the tracker where ABI displays each value.

Keep the Elgato projector open.

Double-click:

```text
calibrate.bat
```

Follow every prompt carefully.

You will select areas for:

## Result screen

Select a stable post-raid results area containing the extraction or failure result.

The tracker uses:

- A result-screen visual template
- A successful extraction template
- A failed-result template
- OCR words such as `EXTRACTED`, `FAILED`, `ELIMINATED`, or `MIA`

## Operator kills

Select only the number showing operator kills.

Avoid selecting nearby labels or other numbers.

## Koen value

Select the Koen number shown in this format:

```text
123,456
```

Also select a nearby Koen-specific icon or label as the Koen anchor.

The tracker reads Koen whenever any calibrated Koen layout and its anchor are visible.

## Stash value

Select the three-digit stash number, for example:

```text
274
```

The default configuration treats that as:

```text
274,000,000
```

Also select a nearby stash-specific icon or label as the stash anchor.

The tracker reads stash whenever any calibrated stash layout and its anchor are visible.

## Important calibration rules

- Use the same ABI resolution you will use while streaming.
- Keep ABI UI scaling unchanged.
- Keep the OBS projector size consistent.
- Select the smallest reliable area.
- Avoid animated backgrounds.
- Avoid selecting multiple unrelated numbers.
- Leave important screens visible long enough to select them.

Calibration creates `config.json` and images inside the `templates` folder.

---

# 10. Add the live overlay to your normal OBS scene

Return to your normal stream scene.

Add a new OBS Browser Source.

Use this URL:

```text
http://127.0.0.1:3030/
```

Set:

```text
Width: 1920
Height: 1080
```

Place the Browser Source above your Elgato gameplay source.

Your scene order may look like:

```text
Camera
Alerts
ABI Tracker Browser Source
Elgato Gameplay
```

Do not add the ABI Tracker Browser Source to the `ABI OCR Feed` scene.

Otherwise, the tracker may see its own overlay.

---

# 11. Start the tracker

Keep these open:

- OBS
- The Elgato Windowed Projector
- ABI on the gaming PC

Then double-click:

```text
run_tracker.bat
```

Keep the command window open.

The tracker stops when that command window closes.

The tracker pages are:

Control panel:

```text
http://127.0.0.1:3030/control
```

Viewer overlay:

```text
http://127.0.0.1:3030/
```

Open the control panel in a web browser on the streaming PC.

---

# 12. Understand the live status panel

The control panel now shows:

## OBS projector

`Connected` means the tracker found the projector and can capture it.

`Not found` means:

- The projector is closed
- The projector is minimized
- OBS is closed
- The tracker found no visible window containing `Projector`

## Koen screen

`Detected` appears only when the calibrated Koen anchor is visible.

During gameplay or other menus it should say `Not detected`.

## Stash screen

`Detected` appears only when the calibrated stash anchor is visible.

## Results screen

`Detected` appears while the post-raid results area or a recognized result keyword is visible.

## Tracker state

- `waiting`: watching for a results screen
- `reading`: reading result and kills
- `recorded`: raid recorded and waiting for the results screen to disappear

## Last OCR reading

Shows the most recent Koen or stash OCR value and confidence.

## Last result classification

Shows whether the result came from:

- `template`
- `ocr`
- `template+ocr`

It may also show the matched word.

## Last raid recorded

Shows the latest recorded result and operator kills.

---

# 13. Start a new session correctly

Koen and stash track the change from your session starting values.

Example:

```text
Starting Koen: 425,681
Current Koen: 610,000
Overlay change: +184,319
```

Before clicking `Start New Session`:

1. Open the ABI Koen screen.
2. Leave it visible for several seconds.
3. Confirm the control panel shows:
   - Koen screen detected
   - A correct last OCR Koen value
4. Open the ABI stash screen.
5. Leave it visible for several seconds.
6. Confirm the control panel shows:
   - Stash screen detected
   - A correct last OCR stash value
7. Enter those current values in the session section if they are not already shown.
8. Give the session a name.
9. Click `Start New Session`.

Both overlay changes should begin at zero.

If a starting field is left blank, the first successful OCR reading becomes its baseline.

---

# 14. Normal stream workflow

## During a raid

The tracker ignores normal gameplay because Koen, stash, and result anchors are not visible.

## After a raid

1. Leave the result screen visible for approximately three seconds.
2. The tracker detects the result screen.
3. It classifies extracted or failed.
4. It reads operator kills.
5. It records the raid once.
6. It waits for the result screen to disappear before allowing another raid.

## While moving through menus

You may scroll through ABI menus normally.

The tracker updates only when it recognizes:

- The Koen anchor
- The stash anchor
- The results screen or known result words

Normal inventory, market, loadout, lobby, and gameplay screens should be ignored.

## Updating Koen and stash

Whenever you visit the matching screen:

1. Leave it visible for roughly two to three seconds.
2. The tracker takes repeated OCR readings.
3. It updates only after the readings agree.

You do not need to visit the screens after every raid unless you want the overlay money values updated immediately.

---

# 15. Successful and failed raid detection

The tracker uses visual templates and OCR keywords.

Default successful keywords include:

```text
SUCCESSFUL EXTRACTION
EXTRACTION SUCCESSFUL
SUCCESSFUL EVACUATION
EXTRACTED
EVACUATED
SURVIVED
```

Default failed keywords include:

```text
EXTRACTION FAILED
FAILED
ELIMINATED
MIA
MISSING IN ACTION
TIME EXPIRED
KILLED IN ACTION
DEFEAT
```

These are stored in `config.json` under:

```json
"result_keywords"
```

You can add another exact phrase if ABI uses a result phrase not currently listed.

---

# 16. Reds

Reds are manual because reliably recognizing every red item from changing inventory screens would be much less accurate.

Use the control panel buttons or hotkeys:

```text
Ctrl + Shift + R = add one red
Ctrl + Shift + E = remove one red
Ctrl + Shift + U = undo the last raid
```

---

# 17. Correcting mistakes

The control panel allows you to:

- Set current Koen manually
- Set current stash manually
- Add or remove reds
- Add a raid manually
- Edit an existing raid
- Delete a raid
- Undo the last raid

Use manual correction whenever OCR is wrong instead of restarting the entire session.

---

# 18. Troubleshooting

## `run_tracker.bat` closes immediately

Run `setup.bat` again.

Confirm Python works:

```text
python --version
```

Check the error displayed in the command window.

## Projector says `Not found`

- Open OBS.
- Open `Windowed Projector (Source)` for the Elgato.
- Do not minimize it.
- Close other projector windows.
- Run `check_projector.bat`.

## Projector is connected but screens are never detected

Re-run:

```text
calibrate.bat
```

Confirm the projector size and ABI resolution match the calibration setup.

## Koen or stash reads the wrong number

- Select a smaller number-only region.
- Select a more unique anchor.
- Keep the screen visible longer.
- Check the `debug` folder.
- Enter the correct value manually.
- Re-run calibration.

## Result screen is not detected

- Leave the result screen visible longer.
- Recalibrate the result area.
- Select stable result text instead of animation.
- Add the exact result phrase to `result_keywords`.
- Check the live status panel.

## Operator kills are wrong

- Recalibrate the operator-kill region.
- Select only the number.
- Avoid nearby statistics.
- Correct the raid in the control panel.

## A raid is counted twice

The tracker waits for the result screen to disappear.

If duplicates still occur, increase this value in `config.json`:

```json
"result_cooldown_seconds": 12
```

## OBS overlay is blank

Confirm:

- `run_tracker.bat` is open
- The Browser Source URL is exactly `http://127.0.0.1:3030/`
- Browser Source size is 1920×1080
- The tracker and OBS are on the same streaming PC

Test this in a browser:

```text
http://127.0.0.1:3030/api/session
```

If JSON appears, the server is running.

## Overlay values are not changing

Open the control panel and inspect:

- Projector status
- Matching screen detection
- Last OCR reading
- Last error
- Last result classification

---

# 19. Recommended first test

Before using it live, run several test cases:

1. Open Koen and confirm the correct value.
2. Open stash and confirm the correct value.
3. Start a new session.
4. Show a successful extraction screen.
5. Show a failed or eliminated screen.
6. Test a zero-kill raid.
7. Test a multiple-kill raid.
8. Move through unrelated menus.
9. Confirm unrelated screens do not change values.
10. Confirm the overlay updates in OBS.
11. Correct one raid manually.
12. Restart the tracker and confirm session data remains.

Do not rely on it for a full live stream until these tests pass with your exact ABI resolution and Elgato feed.

---

# 20. Important files

```text
setup.bat
```

Installs the required Python packages.

```text
check_projector.bat
```

Shows what the tracker is capturing.

```text
calibrate.bat
```

Creates screen regions and visual templates.

```text
run_tracker.bat
```

Starts tracking, the control panel, and the OBS overlay.

```text
config.json
```

Stores your calibration and settings.

```text
session.json
```

Stores the active session and raid history.

```text
templates\
```

Stores the images used for screen detection.

```text
debug\
```

Stores OCR screenshots used for troubleshooting.

---

# 21. Daily quick-start checklist

For every stream:

1. Start the gaming PC and ABI.
2. Start the streaming PC.
3. Open OBS.
4. Confirm the Elgato is working.
5. Open the Elgato `Windowed Projector (Source)`.
6. Run `check_projector.bat` if needed.
7. Run `run_tracker.bat`.
8. Open `http://127.0.0.1:3030/control`.
9. Confirm the projector says `Connected`.
10. Open Koen and confirm its reading.
11. Open stash and confirm its reading.
12. Start a new session.
13. Switch to your normal OBS stream scene.
14. Start streaming.
15. Leave result screens visible for several seconds after every raid.


# Multiple Koen and stash screens

The tracker now supports multiple ABI screen layouts for both Koen and stash.

During calibration, add every screen where you regularly see the value, such as:

- Lobby
- Storage
- Market
- Contacts or vendor screens
- Loadout
- Gunsmith
- Mail or reward screens

Each layout stores:

- Its own value location
- Its own nearby identifying anchor
- Its own anchor template
- A readable name shown in the live status panel

The tracker checks the calibrated layouts and reads the value from whichever matching screen is currently visible.

Example:

```text
Koen Layout 1: Main Lobby
Koen Layout 2: Market
Koen Layout 3: Contacts
```

If you buy equipment on a calibrated Market screen and the displayed Koen value changes, the tracker normally updates after three matching reads. With the default settings, that is usually about two seconds.

It cannot update from a screen where Koen is not visible or from a layout that has not been calibrated.

To add more layouts later, run:

```text
calibrate.bat
```

The current calibration process rebuilds all Koen and stash layouts, so add every layout you want during that run.

---

# Does the tracker need to be started after every reboot?

Yes, the tracker program must be running for OCR and the OBS browser overlay to work.

You have two choices.

## Manual startup

After restarting Windows:

1. Open OBS.
2. Open the Elgato projector if using projector mode.
3. Double-click:

```text
run_tracker.bat
```

4. Leave it running during the stream.

## Automatic Windows startup

After completing setup and calibration, double-click:

```text
install_startup.bat
```

This adds the tracker to your Windows Startup folder.

The tracker will then launch automatically each time you sign in to Windows.

To disable automatic startup, double-click:

```text
remove_startup.bat
```

Automatic startup does not automatically open OBS. OBS still needs to be running for direct OBS WebSocket capture, or the projector must be open when using projector mode.

The tracker keeps retrying if OBS is not ready yet.

---

# Do you need to recalibrate every day?

No.

A normal computer restart does not erase calibration. The regions and templates stay in:

```text
config.json
templates\
```

Recalibrate only when something affecting the captured layout changes, including:

- ABI game resolution
- ABI UI scale
- Windows display scaling
- OBS base canvas resolution
- OBS source scaling or cropping
- OBS WebSocket screenshot dimensions
- Projector size, if using projector mode
- Moving to a different capture source layout
- An ABI update changing the relevant menus
- Consistently incorrect or missed OCR

You normally do not need to recalibrate after:

- Restarting the PC
- Restarting OBS
- Starting a new stream
- Starting a new tracker session
- Buying or selling items
- Changing OBS scenes, provided the clean OCR source remains the same

A good rule is:

```text
Same pixels in the same positions = no recalibration needed
```


# Overlay appearance and adjustment

The live browser overlay uses:

```text
overlay\abi_top_bar.png
```

as its full 1920×1080 transparent background. Only the top ABI bar is visible; the rest of the source is transparent so gameplay remains visible.

The tracker places these live values into the matching panels:

```text
RAIDS          extracted raids / total raids
REDS           manually tracked red items
KILLS          total operator kills
STASH CHANGE   current stash minus starting stash
KOEN CHANGE    current Koen minus starting Koen
```

A sample image is included at:

```text
overlay\overlay_preview.png
```

To adjust number placement, open:

```text
overlay\index.html
```

The shared vertical position is controlled by:

```css
.stat {
  top: 92px;
  font-size: 38px;
}
```

Each horizontal position is controlled separately:

```css
#raids { left: 27.0%; }
#reds  { left: 42.15%; }
#kills { left: 55.45%; }
#stash { left: 70.55%; }
#koen  { left: 86.85%; }
```

Increase `top` to move all values down. Decrease it to move them up. Change an individual `left` percentage to move only that value horizontally.

In OBS, use a browser source sized:

```text
Width: 1920
Height: 1080
```

Do not crop the browser source unless you intentionally want only the top bar.


# Browser Source Size (Recommended)

Use these OBS Browser Source dimensions:

```text
Width: 1920
Height: 200
```

The overlay is now a compact transparent bar instead of a full 1920×1080 browser source.


The values briefly glow and enlarge whenever they change. Positive economy changes flash green, while decreases flash red.


# Final Overlay Configuration (Current)

## OBS Browser Source
- Width: **1920**
- Height: **200**

Use the included approved header image without modifying it.

## Current Number Alignment

```css
.stat {
    top: 82px;
    font-size: 32px;
}

#raids { left: 27.50%; }
#reds  { left: 42.34%; }
#kills { left: 58.13%; }
#stash { left: 71.77%; }
#koen  { left: 89.32%; }
```

The live values are centered directly beneath:

- RAIDS
- REDS
- KILLS
- STASH
- KOEN

## Daily Use

You do **not** need to recalibrate every day.

Typical startup:

1. Boot Windows.
2. Open OBS.
3. Start Arena Breakout: Infinite.
4. If Windows Startup is enabled, the tracker launches automatically. Otherwise run `run_tracker.bat`.
5. Verify the overlay appears.
6. Click **Start Session**.

## Recalibrate Only If

- Game resolution changes
- UI scale changes
- OBS scaling/cropping changes
- ABI updates the interface
- OCR becomes consistently inaccurate

Restarting Windows, OBS, or the tracker does not require recalibration.

# One-Click Installation, Calibration, and Launch

Double-click:

```text
SETUP_AND_RUN.bat
```

The launcher automatically:

1. Checks for **Python 3.11**.
2. Installs Python 3.11 through Windows Package Manager when missing.
3. Checks for and installs **Tesseract OCR**.
4. Creates an isolated `.venv` Python environment.
5. Installs everything from `requirements.txt`.
6. Runs `calibrate.py` during the first setup.
7. Saves the completed calibration state.
8. Starts the tracker with `app.py`.

## Before First Calibration

Open OBS and Arena Breakout: Infinite before calibration begins. Use the same display arrangement, game resolution, UI scale, OBS scaling, and projector setup you plan to use during streams.

## Normal Daily Launch

After setup, use either:

```text
SETUP_AND_RUN.bat
```

or the quicker:

```text
RUN_TRACKER.bat
```

Completed installation and calibration steps are skipped automatically.

## Force Recalibration

```text
SETUP_AND_RUN.bat --recalibrate
```

Use this after changing game resolution, UI scale, OBS scaling or cropping, capture source, or monitor arrangement.

## Skip Calibration

```text
SETUP_AND_RUN.bat --skip-calibration
```

Only use this when a valid calibration already exists.

## One-Click Installer Requirements

- Windows 10 or Windows 11
- Internet access during first setup
- Windows Package Manager (`winget`)
- Permission to install Python and Tesseract

If `winget` is unavailable, install or update **App Installer** from Microsoft Store, then run the setup again.

Keep the PowerShell window open while the tracker runs. Closing it stops the tracker.
