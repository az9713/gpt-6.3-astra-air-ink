# Air Ink

Write in the air with your index finger. Air Ink follows your fingertip, draws the strokes, and shows its best reading beside your handwriting. Export an MP4 of the moving hand outline and ink without showing your face.

![Air Ink reading a synthetic five-stroke “Hello” in the writing studio](docs/air-ink.png)

## Run on Windows

Install Python 3.13 with Tk, Google Chrome, and FFmpeg. Make sure PowerShell can find `python` and `ffmpeg`, then run these commands from the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_assets.py
.\.venv\Scripts\python.exe air_web.py --open
```

Setup downloads and verifies the hand tracker and two handwriting models. After that, double-click **Open Air Ink Web.cmd** to run offline.

## Try it

1. Click **Start camera** and point to draw. Make a loose fist to lift the pen, or use **Draw with pointer**.
2. Click **Finish take** to see the local guess. If it looks wrong, click **Read again** to try the second model.
3. Press **Play** to review the strokes or use the download arrow to save the video.

The app saves hand coordinates, ink, guesses, and replays in `takes/`. It does not save camera frames or microphone audio. Handwriting can still identify you, so review videos before sharing.

[Gestures, model details, and troubleshooting](docs/guide.md)
