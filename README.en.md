# PilotDeck — webcam head tracking for Microsoft Flight Simulator 2020/2024

Free, local, no TrackIR needed. A webcam + MediaPipe Face Landmarker (CPU) gives 6DoF head
pose written to the TrackIR/FreeTrack shared memory that MSFS reads.

> French version: [README.md](README.md)

## Download
- **`PilotDeck-vX-windows-x64.zip`** — Windows x64 executable built & self-tested by CI
  (unzip, run `PilotDeck.exe`).
- `PilotDeck-vX-windows-x64-portable.zip` — embedded-Python fallback (`PilotDeck.bat`).

## Features
- 6DoF pose (yaw, pitch, roll, X/Y/Z) at a fixed **120 Hz output** (extrapolated) regardless
  of camera FPS; One-Euro adaptive smoothing.
- MediaPipe Face Landmarker, 100 % local, matrix-based rigid pose (jaw motion ignored).
- Lightweight non-cloud app, light "paper & ink" UI, first-run wizard (camera → lighting → seating).
- **Aircraft profiles** (SimConnect `TITLE`): settings are auto-saved/restored per aircraft.
- **Auto-pause** (optional, SimConnect): pauses tracking outside the cockpit (menus, world map,
  external/drone views) and when the sim is paused.
- Rebindable global hotkeys (F1–F12, Insert, Home…) + joystick buttons (winmm).
- Per-axis invert, deadzone, gains, **expo** curve, translation gain, built-in presets.
- Face box overlay in the camera preview; live stats (jitter, inference ms, fps, latency ms).
- Safe bridge: NPClient registry key backed up and restored on exit; single-instance lock;
  `error.log`, `pilotdeck.log` (+ `--verbose`), camera negotiation notes in Diagnostics.
- Optional MSFS autostart (exe.xml block), profile import/export (JSON).

## Install (MSFS)
1. Start **PilotDeck** before MSFS.
2. In MSFS: `Settings → Controls` → bind **EYE/HEAD TRACKING TOGGLE**.
3. Defaults: `F9` recenter, `F10` pause.

## SimConnect (optional)
Auto-pause and aircraft profiles need `SimConnect.dll` from the MSFS 2024 SDK
(`C:\MSFS 2024 SDK\SimConnect SDK\lib\`) or a copy next to `PilotDeck.exe` /
`%LOCALAPPDATA%\PilotDeck\`. Without it the app works exactly as before.

## Development
- Python 3.12, PySide6-Essentials, MediaPipe, OpenCV, NumPy.
- Tests: `python -m pytest -q` (56 tests) · `python -m pilotdeck --self-test` (15 checks on Linux, 19 on Windows).
- Spec: `docs/SPEC.md`, architecture: `docs/ARCHITECTURE.md`, testing: `docs/TESTING.md`.
