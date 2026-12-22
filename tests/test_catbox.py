import io
from pathlib import Path
from unittest import mock

import pytest

from bloguero import catbox


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _answer(payload: bytes) -> _Response:
    return _Response(payload)


def test_upload_rejects_other_extensions(tmp_path: Path):
    path = tmp_path / "foto.webp"
    path.write_bytes(b"x")
    with pytest.raises(RuntimeError, match="JPG, JPEG, PNG o GIF"):
        catbox.upload_image(path)


def test_upload_rejects_images_over_200_mb(tmp_path: Path):
    path = tmp_path / "grande.png"
    path.write_bytes(b"x")
    fake_stat = mock.Mock(st_size=201 * 1024 * 1024)
    with mock.patch.object(Path, "stat", return_value=fake_stat), pytest.raises(
        RuntimeError, match="200 MB"
    ):
        catbox.upload_image(path)


def test_upload_sends_a_multipart_form_and_returns_the_url(tmp_path: Path):
    path = tmp_path / "foto.PNG"
    path.write_bytes(b"\x89PNG-datos")
    seen = {}

    def fake(request, timeout=0):
        seen["url"] = request.full_url
        seen["body"] = request.data
        seen["type"] = request.get_header("Content-type")
        seen["ua"] = request.get_header("User-agent")
        return _answer(b"https://files.catbox.moe/abc.png\n")

    with mock.patch("urllib.request.urlopen", fake):
        url = catbox.upload_image(path)

    assert url == "https://files.catbox.moe/abc.png"
    assert seen["url"] == catbox.IMAGE_UPLOAD_URL
    assert seen["type"].startswith("multipart/form-data; boundary=")
    assert seen["ua"] == "Bloguero"
    assert b'name="reqtype"' in seen["body"]
    assert b"fileupload" in seen["body"]
    assert b"\x89PNG-datos" in seen["body"]


def test_upload_rejects_a_response_that_is_not_a_url(tmp_path: Path):
    path = tmp_path / "foto.jpg"
    path.write_bytes(b"x")
    with mock.patch(
        "urllib.request.urlopen", lambda request, timeout=0: _answer(b"Error: algo")
    ), pytest.raises(RuntimeError, match="Catbox rechazó la imagen: Error: algo"):
        catbox.upload_image(path)


def test_upload_rejects_empty_response(tmp_path: Path):
    path = tmp_path / "foto.gif"
    path.write_bytes(b"x")
    with mock.patch(
        "urllib.request.urlopen", lambda request, timeout=0: _answer(b"   ")
    ), pytest.raises(RuntimeError, match="respuesta vacía"):
        catbox.upload_image(path)
