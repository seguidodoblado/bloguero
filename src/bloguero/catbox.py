"""Subida de imágenes a Catbox."""

from __future__ import annotations

import mimetypes
import urllib.request
import uuid
from pathlib import Path

from bloguero.i18n import _

IMAGE_UPLOAD_URL = "https://catbox.moe/user/api.php"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif"}
MAX_IMAGE_SIZE = 200 * 1024 * 1024


def upload_image(filename: str | Path) -> str:
    """Sube una imagen a Catbox y devuelve su URL pública."""
    file_path = Path(filename)
    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise RuntimeError(_("Solo se admiten imágenes JPG, JPEG, PNG o GIF."))
    if file_path.stat().st_size > MAX_IMAGE_SIZE:
        raise RuntimeError(_("La imagen supera el límite de 200 MB."))

    safe_name = file_path.name.replace('"', "_").replace("\r", "_").replace("\n", "_")
    boundary = f"----Bloguero{uuid.uuid4().hex}"
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="reqtype"\r\n\r\n'
        f"fileupload\r\n"
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="fileToUpload"; filename="{safe_name}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + file_path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()

    request = urllib.request.Request(IMAGE_UPLOAD_URL, data=body, method="POST")
    request.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    request.add_header("User-Agent", "Bloguero")
    with urllib.request.urlopen(request, timeout=60) as response:
        result = response.read().decode().strip()
    if not result.startswith(("http://", "https://")):
        detail = result or _("respuesta vacía")
        raise RuntimeError(_("Catbox rechazó la imagen: {body}").format(body=detail))
    return result
