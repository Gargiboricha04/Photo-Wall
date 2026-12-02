# Visitor Photo Slideshow

Photo Wall is a visitor photo slideshow. Visitors enter a name, choose or drop photos, review their selection, and confirm permission to show them on a shared screen. An open slideshow picks up the upload automatically and displays each photo for eight seconds by default. Returning visitors use their saved code to include their earlier photos. The same code opens **My photos**, where they can remove individual photos or withdraw consent and remove all saved photos.

## Run locally

Requires Python 3.10 or newer and a browser with JavaScript. The app uses Flask, SQLite, Pillow, and plain HTML, CSS, and JavaScript.

In PowerShell, from the repository folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

On macOS and Linux, use `.venv/bin/python` in place of the Windows virtual environment executable.

Open [the upload form](http://127.0.0.1:8000/) and [the display](http://127.0.0.1:8000/display) in separate tabs. Leave the display open, upload a photo you have permission to share, and save the return code. After it plays, upload a different photo with the same name and code. The display plays the new photo, then the earlier one.

For a phone or TV on the same trusted network, copy `.env.example` to `.env`, set `HOST=0.0.0.0`, and restart the server. Use the computer's local network IP in both URLs in place of `127.0.0.1`. The devices must be able to reach the computer on the configured port. On a computer display, use the browser's fullscreen mode.

## Checks

```powershell
.\.venv\Scripts\python -m unittest -v
```

The tests cover first and returning visits, persistence, consent, invalid uploads, metadata removal, expiry, simultaneous uploads, private photo access, and consent withdrawal. Use synthetic photos for demos when possible.

See [Assumptions](ASSUMPTIONS.md), [Architecture](ARCHITECTURE.md), and the [AI log](AI_LOG.md).
