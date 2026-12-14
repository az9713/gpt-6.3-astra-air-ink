# Air Ink guide

## Browser studio

Double-click **Open Air Ink Web.cmd** to open [Air ink](http://127.0.0.1:8786/). Close the desktop tracker first. Click **Start camera** and allow access. The camera is off until requested.

* Point with just the index finger to draw. To stop, curl it toward the palm into a loose fist. Wait for **Pen lifted**, move your hand, then point again. For manual control, select **Manual pen (Space)** and hold Space to draw.
* Hold a V for one second to erase the last stroke. Spread the fingers for two seconds to clear. The buttons above the canvas and keys Z, C and R also erase one stroke, erase all and restore.
* **Pause camera**, Escape, hiding the tab or reaching five minutes stop capture. **Resume camera** keeps the same strokes. Pointer drawing is also available. **Discard take** asks for confirmation when ink is present.
* **Finish take** or Enter saves the take, stops the camera, shows a local guess and makes a video. Choose **Handwriting** for one line of text, or **One symbol** for a capital letter, digit or simple shape. The local model can misread messy handwriting. Click **Read again** beside the guess for a second interpretation. The second model reads your saved strokes locally at two pen widths. It can take several seconds. A trailing question mark indicates uncertainty. Click **Show first** or **Show second** to select which reading to replay or download. Both videos are kept, with the new version under the take’s second subfolder. No chat, login or network is required.
* Handwriting uses [Microsoft TrOCR](https://huggingface.co/microsoft/trocr-small-handwritten) with [Xenova's quantized ONNX files](https://huggingface.co/Xenova/trocr-small-handwritten/tree/02bea33ca09a70e2e2d91140a7e6e1a729606a5b) stored in ocr/. The second reader uses [TrOCR Base](https://huggingface.co/microsoft/trocr-base-handwritten) with [quantized weights](https://huggingface.co/Xenova/trocr-base-handwritten/tree/e301d1c4c4d4ece88f164518eb7aee07062eaca2) in ocr-base/. Inference uses onnxruntime and tokenizers on the local machine. Only the ink is rasterized. Single-symbol matching uses local Air Writer templates.
* Press Play to watch hand movement and see the guess at the end. The down arrow saves the standard video. Select **Record screen** to create a shareable MP4 of the browser presentation. After processing, use **Save screen video**. The export captures the app's replay at 24 frames per second in a separate local Chrome tab without the desktop, microphone, other takes or camera images. It is a reconstruction from your timed strokes. It does not capture your live desktop session.

The web server binds to loopback only. Takes are local files, accessible to other processes or users on Windows. Share only the exported video. The app uses the local MediaPipe Tasks Vision bundle and WASM files from Air Writer (license in web/mediapipe/LICENSE), the same hand model as the desktop app, Python, FFmpeg, Chrome and Playwright. No external recognition service is configured.

To capture an already reviewed take from the command line while the server is running, use `python screen_replay.py "takes/FOLDER"`. The output is **Air ink - screen replay.mp4**. To test with an isolated temporary library, use `python test_web.py`. Add `--camera` to test pause, resume and backgrounding with a simulated camera in Chrome.

## Troubleshooting

* If the camera is unavailable, close other camera apps and allow camera access for the local studio in Chrome. You can test recognition with **Draw with pointer**.
* If the pen lifts in the middle of a stroke, try **Manual pen (Space)**. For overlapping letters, leave a wider gap and lift your pen before moving between words.
* If an export fails, check that `ffmpeg -version` works in PowerShell. If a reader cannot start, rerun `.\.venv\Scripts\python.exe setup_assets.py` from the project folder to check the local files.

## Desktop tracker

Double-click **Start Air Ink.cmd** on Windows. Click in the Air ink window if it loses focus. Keep one hand visible. The camera image is mirrored, so write as though the screen were a whiteboard facing you. Move your whole hand with the index finger extended. Get the fingertip ring into position before holding Space.

| Action | Control |
| --- | --- |
| Draw | Hold Space with your other hand |
| Move to another part of the page | Release Space |
| Remove the last stroke | Z, Undo, or show a two-finger V for 1 second |
| Erase the page | C, Clear, or spread all fingers for 2 seconds |
| Restore the most recent erase before drawing again | R |
| Save and stop the camera | Enter or Finish |
| Close and discard an unfinished take | Esc or Stop |

For gesture controls, release Space and face your palm toward the camera. The gold bar shows the hold time. Lower the hand before it fills to cancel. Return to a neutral pose for half a second between commands. Gestures are disabled while drawing. A tracking gap or jump can split a single movement into more than one stroke. A completed take closes the camera. Use New take to start another. Review Air Ink.cmd opens the latest saved take. Select Play replay to watch a completed video.

The camera closes after ten minutes, after five minutes of a take, or after two minutes without new ink once drawing has started. Existing ink is saved at timeout. Avoid sensitive text. Although no face or microphone data is saved, handwriting and hand motion can still be personal.

## Reading a take

The tracker works locally. It stores projected hand joints, time and smoothed ink coordinates in motion.json and the visible scribble in ink.png in a dated folder under takes. The application never saves camera frames. The video renderer has no camera input. It replays the hand diagram and ink, shortens long pauses between strokes and ends with the guess beside the original trace.

For an automatic reading of a recording made with the desktop tracker, open the browser studio, select **Saved takes**, choose the take and click **Read again**. The command to add a reading is `python replay.py "takes/FOLDER" "GUESS"`. This creates Air ink.mp4 and Reading.png and places the reading on the captured screen if still open. Re-rendering the same take replaces those outputs.
