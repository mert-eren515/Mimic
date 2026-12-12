# Mimic

A simple mouse and keyboard macro recorder built with Python, Tkinter and `pynput`.

## Download

Download `Mimic.exe` from the [Releases](../../releases/latest) and run it. No Python needed (Windows only).

Windows may show a SmartScreen warning because the app isn't signed. Click **More info → Run anyway**.

## Run from source

### Requirements

- Python 3 (tested with 3.14)
- pynput (version pinned in `requirements.txt`)

```bash
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

| Key | Action |
| --- | --- |
| F6  | Start/stop recording |
| F7  | Start/stop playback |
| ESC | Quit |

- Recordings are saved to `recording.json` in the folder Mimic is started from.
- **Repeat** sets how many times the recording plays (1–999).
- Set **Repeat** to `-1` to play the recording once in reverse.
- Don't use your mouse while playback is running.
- When playback ends or is stopped, any key or mouse button it was still holding down is released.

> **Privacy:** everything you type while recording, passwords included, is saved as plain text in `recording.json`. Don't record while typing secrets, and check a recording before sharing it.

## Development

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
```

Run the tests, the linter and the format check:

```bash
pytest
ruff check .
ruff format --check .
```

The tests never move the mouse or press keys: playback goes to stub controllers.

### Build the exe

```bash
pyinstaller --onefile --windowed --name Mimic main.py
```

The result is `dist/Mimic.exe`.
