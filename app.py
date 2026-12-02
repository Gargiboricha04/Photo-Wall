import hashlib
import io
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_FILES = 5
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 24_000_000
FORMATS = ("JPEG", "PNG", "WEBP")

SCHEMA = """
CREATE TABLE IF NOT EXISTS visitors (
    id INTEGER PRIMARY KEY,
    name_key TEXT NOT NULL,
    code_hash TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_id INTEGER NOT NULL REFERENCES visitors(id),
    jpeg BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS photos_visitor ON photos(visitor_id);
CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_id INTEGER NOT NULL REFERENCES photos(id),
    started_at REAL
);
"""


def normalize_photo(upload):
    try:
        raw = upload.stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Each photo must be 5 MB or smaller.")

        with Image.open(io.BytesIO(raw), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Each photo must be 24 megapixels or smaller.")
            if getattr(image, "is_animated", False):
                raise ValueError("Choose a still photo instead of an animation.")

            photo = ImageOps.exif_transpose(image)
            photo.thumbnail((1920, 1920))
            rgba = photo.convert("RGBA")
            jpeg = Image.new("RGB", rgba.size, "white")
            jpeg.paste(rgba, mask=rgba.getchannel("A"))
            output = io.BytesIO()
            jpeg.save(output, format="JPEG", quality=87)
            return output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as error:
        raise ValueError("Choose a readable JPG, PNG, or WebP photo.") from error


def create_app(database=None, slide_seconds=8):
    if slide_seconds < 1:
        raise ValueError("SLIDE_SECONDS must be a positive integer.")

    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=MAX_FILES * MAX_BYTES + 1024 * 1024, MAX_FORM_PARTS=16)
    database = Path(database or Path(app.instance_path) / "slideshow.sqlite")
    database.parent.mkdir(parents=True, exist_ok=True)

    def connect():
        connection = sqlite3.connect(database, timeout=10, isolation_level="IMMEDIATE")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    with closing(connect()) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; form-action 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="Choose up to 5 photos, each 5 MB or smaller."), 413

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        app.logger.error("Database error: %s", error)
        return jsonify(error="The slideshow is unavailable. Please try again."), 503

    @app.get("/")
    def upload_page():
        return render_template("upload.html")

    @app.get("/display")
    def display_page():
        return render_template("display.html")

    @app.get("/manage")
    def manage_page():
        return render_template("manage.html")

    def find_visitor(db, name, code):
        if not re.fullmatch(r"[0-9A-F]{12}", code):
            return None
        row = db.execute(
            "SELECT id FROM visitors WHERE name_key = ? AND code_hash = ?",
            (name.casefold(), hashlib.sha256(code.encode()).hexdigest()),
        ).fetchone()
        return row[0] if row else None

    @app.post("/api/library/", defaults={"photo_id": None})
    @app.post("/api/library/<int:photo_id>")
    def photo_library(photo_id):
        name = " ".join(request.form.get("name", "").split())
        code = request.form.get("code", "").strip().upper()
        action = request.form.get("action", "")
        with closing(connect()) as db, db:
            if action in ("remove", "withdraw"):
                db.execute("BEGIN IMMEDIATE")
            visitor_id = find_visitor(db, name, code)
            if visitor_id is None:
                return jsonify(error="That name and return code did not match."), 403

            if action == "withdraw" and photo_id is None:
                db.execute("DELETE FROM queue WHERE photo_id IN (SELECT id FROM photos WHERE visitor_id = ?)", (visitor_id,))
                db.execute("DELETE FROM photos WHERE visitor_id = ?", (visitor_id,))
                db.execute("DELETE FROM visitors WHERE id = ?", (visitor_id,))
                return jsonify()

            if photo_id is None:
                ids = db.execute("SELECT id FROM photos WHERE visitor_id = ? ORDER BY id DESC", (visitor_id,))
                return jsonify(photos=[row[0] for row in ids])

            if action == "remove":
                db.execute(
                    "DELETE FROM queue WHERE photo_id IN (SELECT id FROM photos WHERE id = ? AND visitor_id = ?)",
                    (photo_id, visitor_id),
                )
                removed = db.execute("DELETE FROM photos WHERE id = ? AND visitor_id = ?", (photo_id, visitor_id))
                if not removed.rowcount:
                    return jsonify(error="That photo is no longer available."), 404
                return jsonify()

            row = db.execute(
                "SELECT jpeg FROM photos WHERE id = ? AND visitor_id = ?", (photo_id, visitor_id)
            ).fetchone()
            if row is None:
                return jsonify(error="That photo is no longer available."), 404
            return app.response_class(row[0], mimetype="image/jpeg")

    @app.post("/api/visits")
    def upload_visit():
        name = " ".join(request.form.get("name", "").split())
        code = request.form.get("code", "").strip().upper()
        files = request.files.getlist("photos")
        if not name or len(name) > 80:
            return jsonify(error="Enter a name with 1 to 80 characters.", field="name"), 400
        if code and not re.fullmatch(r"[0-9A-F]{12}", code):
            return jsonify(error="Enter the 12-character return code from your last visit.", field="code"), 400
        if not 1 <= len(files) <= MAX_FILES:
            return jsonify(error="Choose between 1 and 5 photos.", field="photos"), 400
        if request.form.get("consent") != "yes":
            return jsonify(error="Confirm permission to show these photos.", field="consent"), 400

        new_code = not code
        code = code or secrets.token_hex(6).upper()
        try:
            photos = [normalize_photo(upload) for upload in files]
        except ValueError as error:
            return jsonify(error=str(error), field="photos"), 400

        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if new_code:
                visitor_id = db.execute(
                    "INSERT INTO visitors (name_key, code_hash) VALUES (?, ?)",
                    (name.casefold(), hashlib.sha256(code.encode()).hexdigest()),
                ).lastrowid
            else:
                visitor_id = find_visitor(db, name, code)
                if visitor_id is None:
                    return jsonify(error="That name and return code did not match.", field="code"), 400
            previous = [
                row[0] for row in db.execute("SELECT id FROM photos WHERE visitor_id = ? ORDER BY id", (visitor_id,))
            ]
            current = [
                db.execute("INSERT INTO photos (visitor_id, jpeg) VALUES (?, ?)", (visitor_id, photo)).lastrowid
                for photo in photos
            ]
            db.executemany("INSERT INTO queue (photo_id) VALUES (?)", [(photo,) for photo in current + previous])

        return jsonify(new=len(current), previous=len(previous), code=code if new_code else None), 201

    @app.get("/api/slide")
    def current_slide():
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now = time.time()
            db.execute("DELETE FROM queue WHERE started_at <= ?", (now - slide_seconds,))
            slide = db.execute("SELECT id, started_at FROM queue ORDER BY id LIMIT 1").fetchone()
            if slide is None:
                return jsonify(slide=None)
            slide_id, started_at = slide
            if started_at is None:
                started_at = now
                db.execute("UPDATE queue SET started_at = ? WHERE id = ?", (now, slide_id))
            return jsonify(slide=slide_id, remaining_ms=int((started_at + slide_seconds - now) * 1000))

    @app.get("/api/slide/<int:slide_id>/photo")
    def slide_photo(slide_id):
        with closing(connect()) as db:
            photo = db.execute(
                """SELECT photos.jpeg FROM queue JOIN photos ON photos.id = queue.photo_id
                   WHERE queue.id = ? AND started_at > ?""", (slide_id, time.time() - slide_seconds,)
            ).fetchone()
        if photo is None:
            return "", 404
        return app.response_class(photo[0], mimetype="image/jpeg")

    return app


if __name__ == "__main__":
    load_dotenv()
    create_app(slide_seconds=int(os.getenv("SLIDE_SECONDS", "8"))).run(
        host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000"))
    )
