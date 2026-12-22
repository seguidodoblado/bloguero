"""Vistas previas locales de las imágenes que se suben a Catbox.

Al subir una imagen se guarda una copia reducida en la caché, para poder mostrarla al reabrir la entrada sin
descargar nada de la red. Las imágenes que no se subieron desde esta aplicación no tienen copia y el editor
muestra un marcador.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib

from bloguero import store

log = logging.getLogger(__name__)

MAX_PREVIEW_SIZE = 1024  # lado mayor, en píxeles


def _directory() -> Path:
    return store.CACHE_DIR / "images"


def _stem(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:32]


def save(image: str | Path, url: str) -> Path | None:
    """Guarda una copia reducida de `image` asociada a `url`. Devuelve su ruta, o None si no se pudo."""
    target = _directory() / f"{_stem(url)}.png"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(image), MAX_PREVIEW_SIZE, MAX_PREVIEW_SIZE, True)
        pixbuf.savev(str(target), "png", [], [])
    except (GLib.Error, OSError):
        log.debug("No se pudo guardar la vista previa de %s", image, exc_info=True)
        return None
    return target


def lookup(url: str) -> str | None:
    """Ruta de la vista previa local de `url`, si existe."""
    path = _directory() / f"{_stem(url)}.png"
    return str(path) if path.is_file() else None
