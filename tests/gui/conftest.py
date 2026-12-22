"""Andamiaje de las pruebas de interfaz. La primera parte vale para cualquier proyecto GTK 4; la segunda sustituye
los accesos de Bloguero al exterior (Google, llavero, navegador y reinicio)."""
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser

import gi

gi.require_version("Gtk", "4.0")
import keyring
import pytest
from fakes import FakeBlogger, MemoryKeyring
from gi.repository import GLib, Gtk

from bloguero import auth, settings, store
from bloguero.app import BlogueroApplication
from bloguero.ui import window as window_module

# --- Genérico ----------------------------------------------------------------


def pump(condition=lambda: False, timeout: float = 15, what: str = ""):
    """Hace girar el bucle de GTK hasta que se cumpla `condition`."""
    context = GLib.MainContext.default()
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(f"Se agotó el tiempo esperando: {what}")
        if not context.iteration(False):
            time.sleep(0.01)


def settle():
    """Espera a los hilos de trabajo y despacha lo que hayan dejado para la interfaz."""
    pump(lambda: threading.active_count() == 1, what="que terminen los hilos")
    context = GLib.MainContext.default()
    for _ in range(200):
        if not context.iteration(False):
            break


def descendants(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def texts(widget) -> list[str]:
    return [w.get_text() for w in descendants(widget) if isinstance(w, Gtk.Label)]


def button(widget, label: str):
    """El botón visible con ese texto (propio o de una etiqueta interior)."""
    found = [
        w for w in descendants(widget)
        if isinstance(w, Gtk.Button) and w.get_visible()
        and (w.get_label() == label or label in texts(w))
    ]
    assert len(found) == 1, f"botón «{label}»: {len(found)} coincidencias"
    return found[0]


def click(widget, label: str):
    target = button(widget, label)
    assert target.get_sensitive(), f"el botón «{label}» está desactivado"
    target.emit("clicked")


def visible_windows(excluding=()):
    return [w for w in Gtk.Window.list_toplevels() if w.get_visible() and w not in excluding]


def new_window(excluding):
    """Espera a la ventana (diálogo) que aparezca además de las de `excluding`."""
    pump(lambda: visible_windows(excluding), what="que aparezca un diálogo")
    found = visible_windows(excluding)
    assert len(found) == 1
    return found[0]


@pytest.fixture(autouse=True)
def no_silent_errors(monkeypatch, caplog):
    """Una excepción en un callback o un hilo hace fallar la prueba (GTK solo la imprime). También lo que la
    aplicación atrapa y registra: la prueba que provoque un error a propósito debe vaciarlo con `expected_log`."""
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda _type, error, _trace: errors.append(repr(error)))
    monkeypatch.setattr(threading, "excepthook", lambda args: errors.append(repr(args.exc_value)))
    monkeypatch.setattr(sys, "unraisablehook", lambda args: errors.append(repr(args.exc_value)))
    yield
    assert not errors
    logged = [r.getMessage() for r in caplog.get_records("call") if r.levelno >= logging.ERROR]
    assert not logged


@pytest.fixture
def expected_log(caplog):
    def check(*messages: str):
        assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == list(messages)
        caplog.get_records("call").clear()

    return check


@pytest.fixture(autouse=True)
def isolation(monkeypatch):
    """Comprueba el aislamiento que prepara test_gui.py y corta también los accesos desde Python."""
    assert os.environ.get("BLOGUERO_GUI") == "1"
    home = os.environ["HOME"]
    for path in (settings.SETTINGS_PATH, store.DB_PATH, auth.CLIENT_SECRET_PATH):
        assert path.is_relative_to(home), path
    assert [name for _, name in socket.if_nameindex()] == ["lo"], "el proceso tiene red"

    def refuse(*args, **_kwargs):
        raise AssertionError(f"las pruebas de interfaz no salen al exterior: {args}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(webbrowser, "open", refuse)


# --- Bloguero ----------------------------------------------------------------


@pytest.fixture(scope="session")
def app():
    application = BlogueroApplication()
    assert application.register(None)
    return application


@pytest.fixture(autouse=True)
def clean_data(isolation):
    for path in (settings.SETTINGS_PATH, store.DB_PATH, auth.CLIENT_SECRET_PATH):
        path.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def secrets():
    backend = MemoryKeyring()
    previous = keyring.get_keyring()
    keyring.set_keyring(backend)
    yield backend
    keyring.set_keyring(previous)


@pytest.fixture(autouse=True)
def blogger(monkeypatch):
    """Blogger en memoria. `get_credentials` solo se sustituye al iniciar sesión (`sign_in`)."""
    server = FakeBlogger()
    monkeypatch.setattr(window_module, "BloggerClient", lambda _credentials: server)
    return server


@pytest.fixture(autouse=True)
def catbox(monkeypatch):
    """Sustituye la subida a Catbox para que ninguna prueba intente salir a la red."""
    state = {"url": "https://files.catbox.moe/prueba.png", "failure": None, "uploads": []}

    def fake_upload(filename):
        state["uploads"].append(str(filename))
        if state["failure"] is not None:
            raise state["failure"]
        return state["url"]

    monkeypatch.setattr(window_module, "upload_image", fake_upload)
    return state


@pytest.fixture
def sign_in(monkeypatch, secrets):
    def apply():
        keyring.set_password("bloguero", "refresh_token", "token-de-prueba")
        monkeypatch.setattr(auth, "get_credentials", object)

    return apply


@pytest.fixture
def open_window(app):
    opened = []

    def build():
        window = window_module.MainWindow(app)
        opened.append(window)
        window.present()
        settle()
        return window

    yield build
    settle()
    for window in visible_windows():
        window.destroy()
    for window in opened:
        window.destroy()
        window._store.close()
    settle()
