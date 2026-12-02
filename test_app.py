import io
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from PIL import Image
from werkzeug.test import EnvironBuilder

from app import MAX_BYTES, create_app


def picture(color="red", format="PNG"):
    stream = io.BytesIO()
    Image.new("RGB", (24, 16), color).save(stream, format)
    stream.seek(0)
    return stream, "photo." + format.lower()


class SlideshowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "test.sqlite"
        self.app = create_app(self.database)
        self.app.testing = True
        self.client = self.app.test_client()

    def visit(self, name="Casey", code="", consent="yes", photos=None, client=None):
        client = client or self.client
        data = {
            "name": name, "code": code, "consent": consent,
            "photos": [picture()] if photos is None else photos,
        }
        with closing(EnvironBuilder(path="/api/visits", method="POST", data=data)) as request:
            environ = request.get_environ()
            with environ["wsgi.input"]:
                return client.open(environ)

    def next_slide(self):
        return self.client.get("/api/slide").json

    def photo(self, slide_id):
        return self.client.get(f"/api/slide/{slide_id}/photo")

    def test_upload_and_expiration(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/display").status_code, 200)
        self.assertIsNone(self.next_slide()["slide"])
        self.assertEqual(self.visit(photos=[picture(), picture("blue", "WEBP")]).status_code, 201)
        self.assertEqual(self.photo(1).status_code, 404)
        with patch("app.time.time", return_value=100) as clock:
            first = self.next_slide()
            self.assertEqual(first["remaining_ms"], 8000)
            image = self.photo(first["slide"])
            self.assertEqual(image.mimetype, "image/jpeg")
            self.assertEqual(image.headers["Cache-Control"], "no-store")
            clock.return_value = 107.5
            self.assertEqual(self.next_slide(), {"slide": first["slide"], "remaining_ms": 500})
            clock.return_value = 108
            second = self.next_slide()["slide"]
            self.assertNotEqual(first["slide"], second)
            self.assertEqual(self.photo(first["slide"]).status_code, 404)
            clock.return_value = 116
            self.assertIsNone(self.next_slide()["slide"])
            self.visit()
            self.assertGreater(self.next_slide()["slide"], second)
            self.assertEqual(self.photo(second).status_code, 404)

    def test_returning_visit_replays_only_its_photos_after_restart(self):
        first = self.visit("Casey Lee", photos=[picture("red")]).json
        another = self.visit("Casey Lee", photos=[picture("blue")]).json
        self.assertNotEqual(first["code"], another["code"])
        self.assertEqual(self.visit("Wrong name", code=first["code"]).status_code, 400)
        restarted = create_app(self.database).test_client()
        response = self.visit("  CASEY  Lee ", code=first["code"].lower(), photos=[picture("green")], client=restarted)
        self.assertEqual(response.json, {"new": 1, "previous": 1, "code": None})
        pixels = []
        with patch("app.time.time", return_value=100) as clock:
            for _ in range(4):
                data = self.photo(self.next_slide()["slide"]).data
                with Image.open(io.BytesIO(data)) as image:
                    pixels.append(image.getpixel((0, 0)))
                clock.return_value += 8
            self.assertIsNone(self.next_slide()["slide"])
        self.assertEqual(pixels[0], pixels[3])
        self.assertEqual(len(set(pixels[:3])), 3)

    def test_invalid_batch_never_queues_photos(self):
        responses = [
            (self.visit(name="   "), "name"),
            (self.visit(code="bad"), "code"),
            (self.visit(consent=""), "consent"),
            (self.visit(photos=[]), "photos"),
            (self.visit(photos=[picture() for _ in range(6)]), "photos"),
            (self.visit(photos=[picture(), (io.BytesIO(b"not an image"), "fake.png")]), "photos"),
            (self.visit(photos=[(io.BytesIO(b"x" * (MAX_BYTES + 1)), "large.png")]), "photos"),
        ]
        for response, field in responses:
            self.assertEqual(response.status_code, 400, response.json)
            self.assertEqual(response.json["field"], field)
        self.assertIsNone(self.next_slide()["slide"])

    def test_oversized_request_is_rejected(self):
        photos = [(io.BytesIO(b"x" * MAX_BYTES), "large.png") for _ in range(6)]
        self.assertEqual(self.visit(photos=photos).status_code, 413)
        self.assertIsNone(self.next_slide()["slide"])

    def test_animation_and_pixel_limit_rejected(self):
        animation = io.BytesIO()
        first = Image.new("RGB", (24, 16), "red")
        second = Image.new("RGB", (24, 16), "blue")
        first.save(animation, "PNG", save_all=True, append_images=[second], duration=100)
        animation.seek(0)
        self.assertEqual(self.visit(photos=[(animation, "animated.png")]).status_code, 400)
        with patch("app.MAX_PIXELS", 383):
            self.assertEqual(self.visit().status_code, 400)
        self.assertIsNone(self.next_slide()["slide"])

    def test_photo_orientation_and_metadata(self):
        source = io.BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        exif[315] = "Private photographer"
        Image.new("RGB", (24, 16), "red").save(source, "JPEG", exif=exif)
        source.seek(0)
        self.assertEqual(self.visit(photos=[(source, "camera.jpg")]).status_code, 201)
        with Image.open(io.BytesIO(self.photo(self.next_slide()["slide"]).data)) as image:
            self.assertEqual(image.size, (16, 24))
            self.assertFalse(image.getexif())

    def test_concurrent_uploads_keep_each_batch_together(self):
        barrier = Barrier(2, timeout=5)

        def submit(color):
            barrier.wait()
            return self.visit(color, photos=[picture(color), picture(color)], client=self.app.test_client())

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual([r.status_code for r in pool.map(submit, ["red", "blue"])], [201, 201])
        frames = []
        with patch("app.time.time", return_value=100) as clock:
            for _ in range(4):
                frames.append(self.photo(self.next_slide()["slide"]).data)
                clock.return_value += 8
            self.assertIsNone(self.next_slide()["slide"])
        self.assertEqual(frames[0], frames[1])
        self.assertEqual(frames[2], frames[3])
        self.assertNotEqual(frames[0], frames[2])

    def test_private_library_and_withdrawal_update_the_slideshow(self):
        self.assertEqual(self.client.get("/manage").status_code, 200)
        code = self.visit(photos=[picture("red"), picture("green")]).json["code"]
        other_code = self.visit("Second visitor", photos=[picture("blue")]).json["code"]

        def library(action, photo="", name="Casey", key=code):
            return self.client.post(f"/api/library/{photo}", data={"name": name, "code": key, "action": action})

        self.assertEqual(library("list", key="0" * 12).status_code, 403)
        newest, oldest = library("list").json["photos"]
        self.assertEqual(library("view", oldest).mimetype, "image/jpeg")
        self.assertEqual(library("view", oldest).headers["Cache-Control"], "no-store")
        self.assertEqual(library("remove", oldest, "Second visitor", other_code).status_code, 404)
        active = self.next_slide()["slide"]
        self.assertEqual(self.photo(active).status_code, 200)
        self.assertEqual(library("remove", oldest).status_code, 200)
        self.assertEqual(self.photo(active).status_code, 404)
        self.assertEqual(library("list").json["photos"], [newest])
        self.assertEqual(library("withdraw").status_code, 200)
        self.assertEqual(library("list").status_code, 403)
        self.assertEqual(self.visit(code=code).status_code, 400)
        image = self.photo(self.next_slide()["slide"])
        with Image.open(io.BytesIO(image.data)) as photo:
            red, _, blue = photo.getpixel((0, 0))
            self.assertGreater(blue, red)


if __name__ == "__main__":
    unittest.main()
