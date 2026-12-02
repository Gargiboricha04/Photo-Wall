# Photo Wall

Photo Wall is a visitor photo slideshow for a shared screen. Visitors upload photos with permission, and a separate display shows each photo for eight seconds by default. Returning visitors can replay their earlier photos with a private return code.

![Photo Wall upload form with two selected photos ready to submit](docs/screenshots/upload.jpg)

## Run locally

You’ll need Python 3.10 or later and a browser with JavaScript enabled. Open a terminal in the repository folder.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

**macOS and Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

| Page | What it does |
| --- | --- |
| [Upload](http://127.0.0.1:8000/) | Enter a name, choose or drop photos, preview the selection, and confirm permission to share. |
| [Slideshow](http://127.0.0.1:8000/display) | Keep this open on the shared screen. It picks up queued photos automatically. |
| [My photos](http://127.0.0.1:8000/manage) | Use the original name and return code to view saved photos, remove individual photos, or withdraw consent. |

## Demo the visitor flow

1. Open the slideshow in a second tab or on a separate screen.
2. Upload a photo you have permission to share. Save the return code on the confirmation screen.
3. After the photo plays, upload a different photo using the same name and code. The new photo plays first, followed by the earlier photo.
4. Open **My photos** with the same credentials. Removing a photo also removes its queued appearances. Withdrawing consent removes all saved photos and invalidates the code.

### Slideshow

![Slideshow showing a sample image on the shared display](docs/screenshots/slideshow.jpg)

### My photos

![Private photo library showing saved thumbnails and removal controls](docs/screenshots/my-photos.jpg)

## Use a phone or TV

Connect both devices to the same trusted network. Copy `.env.example` to `.env`, set `HOST=0.0.0.0`, and restart the server. Replace `127.0.0.1` in the page links with the server computer’s local IP address. On the TV or computer display, open `/display` and use the browser’s fullscreen mode if available.

| Setting | Default | Purpose |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | Listen on this computer only by default. |
| `PORT` | `8000` | HTTP port. |
| `SLIDE_SECONDS` | `8` | Seconds allotted to each slide. |

## Photo limits and privacy

- Upload 1–5 still JPG, PNG, or WebP images per visit, up to 5 MiB and 24 megapixels each.
- The server validates each file and re-encodes it without original metadata. A batch with an invalid file is rejected in full.
- The shared display shows images without visitor names. SQLite keeps saved photos locally for replay and management.

## Tests

Using the virtual environment’s Python, run `python -m unittest -v`. The eight tests cover first and returning visits, persistence, required consent, file validation, photo metadata, slide expiry, simultaneous uploads, and private photo removal.

## Project documents

The app uses Flask, SQLite, Pillow, and plain HTML, CSS, and JavaScript.

- [Architecture and data model](ARCHITECTURE.md)
- [Assignment assumptions](ASSUMPTIONS.md)
- [AI interaction log](AI_LOG.md)
