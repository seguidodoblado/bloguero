"""Flujos principales sobre la ventana real. No se ejecutan sueltos: los lanza tests/test_gui.py."""
import subprocess

import pytest
from conftest import button, click, descendants, new_window, pump, settle, texts, visible_windows
from fakes import post
from gi.repository import Gtk

from bloguero import settings
from bloguero.models import Blog
from bloguero.store import Store


def listed(window) -> list[str]:
    return sorted(row[1] for row in window._post_list._store)


def select(window, title: str):
    view = window._post_list._view
    row = next(r for r in view.get_model() if r[1] == title)
    view.get_selection().select_iter(row.iter)
    settle()


def entries(window) -> dict[str, Gtk.Entry]:
    return {w.get_placeholder_text(): w for w in descendants(window._editor)
            if isinstance(w, Gtk.Entry) and w.get_placeholder_text()}


def set_title(window, title: str):
    entries(window)["Título de la entrada"].set_text(title)


def cached(post_id: str):
    reader = Store()
    try:
        return reader.get_post(post_id)
    finally:
        reader.close()


def fill_cache(*posts):
    writer = Store()
    writer.save_blogs([Blog("b1", "Primer blog", "https://uno.invalid")])
    for item in posts:
        writer.save_post(item)
    writer.close()


@pytest.fixture
def online(open_window, sign_in):
    sign_in()
    window = open_window()
    assert listed(window) == ["Borrador", "Publicada"]
    return window


def answer(window, action, label: str | None = None) -> str:
    """Ejecuta `action`, espera su diálogo, pulsa `label` (sin él, su único botón) y devuelve su texto."""
    before = visible_windows()
    action()
    dialog = new_window(before)
    shown = "\n".join(texts(dialog))
    if label:
        click(dialog, label)
    else:   # el botón de cierre lo pone GTK, en el idioma del sistema
        [close] = [w for w in descendants(dialog) if isinstance(w, Gtk.Button) and w.get_label()]
        close.emit("clicked")
    pump(lambda: not dialog.get_visible(), what="que se cierre el diálogo")
    settle()
    return shown


# --- Arranque y sesión -------------------------------------------------------


def test_starts_on_the_login_screen(open_window, blogger):
    window = open_window()
    assert window._stack.get_visible_child_name() == "login"
    assert button(window._login_view, "Conectar con Google")
    assert not blogger.writes


def test_login_without_oauth_client_shows_the_error(open_window):
    window = open_window()
    click(window._login_view, "Conectar con Google")
    settle()
    assert any("client_secret.json" in text for text in texts(window._login_view))
    assert window._stack.get_visible_child_name() == "login"


def test_cached_data_without_session_offers_to_connect(open_window, sign_in):
    fill_cache(post("p1", "Guardada"))
    window = open_window()
    assert window._stack.get_visible_child_name() == "main"
    assert listed(window) == ["Guardada"]
    assert window._offline_bar.get_visible() and window._connect_button.get_visible()

    sign_in()
    click(window._offline_bar, "Conectar con Google")
    settle()
    assert not window._offline_bar.get_visible()
    assert listed(window) == ["Borrador", "Publicada"]


def test_network_failure_keeps_the_cache(open_window, sign_in, blogger, expected_log):
    fill_cache(post("p1", "Guardada"))
    sign_in()
    blogger.failure = OSError("sin red")
    window = open_window()
    assert listed(window) == ["Guardada"]
    assert window._offline_bar.get_visible() and not window._connect_button.get_visible()
    expected_log("Falló _login_worker")


def test_sync_keeps_unsaved_changes_and_prunes_deleted_posts(open_window, sign_in):
    fill_cache(post("p1", "Cambio local", dirty=True), post("borrada", "Borrada en la web"))
    sign_in()
    window = open_window()
    assert listed(window) == ["Cambio local", "Publicada"]
    assert cached("p1").dirty and cached("borrada") is None


# --- Navegación y edición ----------------------------------------------------


def test_filter_and_change_blog(online):
    online._post_list._filter_buttons["live"].set_active(False)
    assert listed(online) == ["Borrador"]
    online._post_list._filter_buttons["live"].set_active(True)

    online._post_list._blog_dropdown.set_selected(1)
    settle()
    assert listed(online) == ["Del segundo"]


def test_editing_is_cached_without_touching_the_blog(online, blogger):
    select(online, "Borrador")
    assert online._editor.title() == "Borrador" and not cached("p1").dirty
    set_title(online, "Cambiado")
    assert cached("p1").title == "Cambiado" and cached("p1").dirty
    assert not blogger.writes


def press(window, tooltip: str):
    """Selecciona todo el cuerpo y pulsa el botón de formato con ese texto de ayuda."""
    rich = window._editor._rich_editor
    rich.buffer.select_range(*rich.buffer.get_bounds())
    next(w for w in descendants(rich)
         if isinstance(w, Gtk.Button) and w.get_tooltip_text() == tooltip).emit("clicked")


def test_bold_is_saved_to_the_blog(online, blogger):
    select(online, "Borrador")
    press(online, "Negrita")
    click(online._editor, "Guardar borrador")
    settle()
    assert blogger.posts["p1"].html == "<p><strong>Texto de Borrador</strong></p>"


@pytest.mark.parametrize(
    ("tooltip", "html"),
    [("Negrita", "<p><strong>Texto de Borrador</strong></p>"),
     ("Cita", "<blockquote>Texto de Borrador</blockquote>"),
     ("Lista con viñetas", "<ul>\n<li>Texto de Borrador</li>\n</ul>")],
)
def test_format_only_change_is_cached(online, tooltip, html):
    select(online, "Borrador")
    press(online, tooltip)
    assert cached("p1").dirty and cached("p1").html == html


def test_removing_format_is_cached(online):
    select(online, "Borrador")
    press(online, "Negrita")
    press(online, "Negrita")
    assert cached("p1").html == "<p>Texto de Borrador</p>"


def test_insert_image_uploads_and_shows_local_preview(online, catbox, tmp_path):
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    # PNG válido de 1x1 píxel rojo
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
        + chunk(b"IEND", b"")
    )
    image = tmp_path / "captura.png"
    image.write_bytes(png)

    select(online, "Borrador")
    rich = online._editor._rich_editor
    rich.buffer.place_cursor(rich.buffer.get_end_iter())
    online._upload_image(str(image))
    settle()

    assert catbox["uploads"] == [str(image)]
    assert '<img src="https://files.catbox.moe/prueba.png">' in online._editor.body_html()
    assert "captura" not in online._editor.body_html()
    assert cached("p1").dirty
    assert any(isinstance(w, Gtk.Picture) for w in descendants(rich.text_view))


def test_insert_image_shows_the_error_from_catbox(online, catbox, tmp_path, expected_log):
    image = tmp_path / "captura.png"
    image.write_bytes(b"datos")
    catbox["failure"] = RuntimeError("Catbox rechazó la imagen: boom")

    select(online, "Borrador")
    shown = answer(online, lambda: online._upload_image(str(image)))
    assert "Catbox rechazó la imagen: boom" in shown
    assert "<img" not in online._editor.body_html()
    assert not cached("p1").dirty
    expected_log("Falló _upload_image_worker")


def test_existing_remote_image_renders_placeholder_without_network(online, blogger):
    blogger.posts["p1"].html = '<p><img src="https://example.invalid/foto.png" alt="Mi foto"></p>'
    online._refresh_posts()
    select(online, "Borrador")
    rich = online._editor._rich_editor
    assert any("Imagen: Mi foto" in text for text in texts(rich.text_view))
    assert not any(isinstance(w, Gtk.Picture) for w in descendants(rich.text_view))
    assert not cached("p1").dirty
    assert online._editor.body_html() == '<p><img src="https://example.invalid/foto.png" alt="Mi foto"></p>'


def test_opening_a_formatted_post_does_not_mark_it_dirty(online, blogger):
    blogger.posts["p1"].html = "<h1>Uno</h1>\n<p><strong>dos</strong></p>"
    online._refresh_posts()
    select(online, "Borrador")
    assert not cached("p1").dirty


# --- Operaciones sobre el blog -----------------------------------------------


def test_new_draft(online, blogger):
    click(online._editor, "Nueva entrada")
    set_title(online, "Recién escrita")
    entries(online)["Etiquetas (separadas por comas)"].set_text("uno, dos")
    click(online._editor, "Guardar borrador")
    settle()
    assert blogger.writes == [("create", "nueva")]
    assert blogger.posts["nueva"].labels == ["uno", "dos"]
    assert "Recién escrita" in listed(online)


def test_publish_and_revert(online, blogger):
    select(online, "Borrador")
    click(online._editor, "Publicar")
    settle()
    assert blogger.posts["p1"].status == "live" and cached("p1").status == "live"

    click(online._editor, "Volver a borrador")
    settle()
    assert blogger.posts["p1"].status == "draft"
    assert [action for action, _ in blogger.writes] == ["update", "publish", "revert"]


def test_schedule(online, blogger):
    select(online, "Borrador")
    online._editor._schedule_check.set_active(True)
    click(online._editor, "Programar")
    settle()
    assert blogger.published_at is not None and blogger.published_at.tzinfo
    assert blogger.posts["p1"].status == "scheduled"


@pytest.mark.parametrize(("label", "deleted"), [("Cancelar", False), ("Borrar", True)])
def test_delete_asks_first(online, blogger, label, deleted):
    select(online, "Borrador")
    shown = answer(online, lambda: click(online._editor, "Borrar"), label)
    assert "Borrador" in shown
    assert ("p1" not in blogger.posts) is deleted
    assert (cached("p1") is None) is deleted


@pytest.mark.parametrize(
    ("label", "title_on_server", "title_in_editor"),
    [("Cancelar", "En la web", "Mía"), ("Usar la de Blogger", "En la web", "En la web"),
     ("Mantener la mía", "Mía", "Mía")],
)
def test_remote_conflict(online, blogger, label, title_on_server, title_in_editor):
    select(online, "Borrador")
    set_title(online, "Mía")
    blogger.update_post("b1", "p1", "En la web", "<p>otra</p>")
    blogger.writes.clear()
    answer(online, lambda: click(online._editor, "Guardar borrador"), label)
    assert blogger.posts["p1"].title == title_on_server
    assert online._editor.title() == title_in_editor
    assert bool(blogger.writes) is (label == "Mantener la mía")


def test_save_without_connection(open_window, blogger):
    fill_cache(post("p1", "Guardada"))
    window = open_window()
    select(window, "Guardada")
    shown = answer(window, lambda: click(window._editor, "Guardar borrador"))
    assert "Sin conexión" in shown
    assert not blogger.writes


def test_save_error_is_shown_and_changes_survive(online, blogger, expected_log):
    select(online, "Borrador")
    set_title(online, "Sin guardar")
    blogger.failure = OSError("fallo del servidor")
    # Falla la comprobación de conflicto (solo se registra) y después el guardado
    shown = answer(online, lambda: click(online._editor, "Guardar borrador"))
    assert "fallo del servidor" in shown
    assert cached("p1").title == "Sin guardar" and cached("p1").dirty
    expected_log("Falló _has_remote_conflict", "Falló _do_save")


# --- Ventanas auxiliares -----------------------------------------------------


def open_from_menu(window, label: str):
    menu = next(w for w in descendants(window.get_titlebar()) if isinstance(w, Gtk.MenuButton))
    menu.popup()
    before = visible_windows()
    click(menu.get_popover(), label)
    return new_window(before)


def test_preferences_are_saved_and_the_app_restarts(online, app, monkeypatch):
    launched, quits = [], []
    monkeypatch.setattr(subprocess, "Popen", lambda command, **_kwargs: launched.append(command))
    monkeypatch.setattr(app, "quit", lambda: quits.append(True))
    preferences = open_from_menu(online, "Preferencias")
    preferences._language_dropdown.set_selected(2)
    preferences._theme_dropdown.set_selected(2)
    click(preferences, "Aplicar y reiniciar")
    assert settings.read_settings() == {"language": "en", "dark_mode": True}
    assert launched == [["/proc/self/exe", "-m", "bloguero.app"]] and quits == [True]


def test_about_dialog(online):
    about = open_from_menu(online, "Acerca de Bloguero")
    assert isinstance(about, Gtk.AboutDialog)
    assert about.get_license_type() == Gtk.License.GPL_3_0
    click(about, "Credits")
    settle()
    all_texts = "\n".join(texts(about))
    assert "Servicios de terceros" in all_texts
    assert "Catbox (subida de imágenes)" in all_texts
    assert "Blogger (Google)" in all_texts
    about.destroy()


def test_application_activation(app):
    settings.write_settings({"dark_mode": True})
    app.activate()
    settle()
    window = app.get_active_window()
    assert window.get_title() == "Bloguero"
    window.destroy()
    window._store.close()


def test_image_uploaded_after_switching_post_is_not_inserted(online):
    select(online, "Borrador")
    stale_session = online._editing_session
    online._new_post()
    shown = answer(
        online,
        lambda: online._on_image_uploaded("/tmp/x.png", "https://files.catbox.moe/x.png", stale_session),
    )
    assert "https://files.catbox.moe/x.png" in shown
    assert "<img" not in online._editor.body_html()


def _png(width: int, height: int) -> bytes:
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + b"\x20\x80\xd0" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def test_image_options_change_size_alignment_and_caption(online, tmp_path):
    from bloguero.ui.rich_text import _ImageView

    image = tmp_path / "ancha.png"
    image.write_bytes(_png(800, 400))
    select(online, "Borrador")
    rich = online._editor._rich_editor
    rich.buffer.place_cursor(rich.buffer.get_end_iter())
    online._upload_image(str(image))
    settle()

    # Una imagen nueva sale centrada y, si es ancha, al tamaño «Grande» de Blogger.
    html = online._editor.body_html()
    assert 'class="separator" style="clear: both; text-align: center;"' in html
    assert 'width="640" height="320"' in html

    [view] = [w for w in descendants(rich.text_view) if isinstance(w, _ImageView)]
    anchor = next(
        rich.buffer.get_iter_at_offset(i).get_child_anchor()
        for i in range(rich.buffer.get_char_count())
        if rich.buffer.get_iter_at_offset(i).get_child_anchor() is not None
    )
    rich._edit_image(anchor, view)
    settle()
    popover = next(w for w in descendants(rich.text_view) if isinstance(w, Gtk.Popover))

    def by_label(label):
        return next(w for w in descendants(popover) if isinstance(w, Gtk.ToggleButton) and w.get_label() == label)

    by_label("Pequeña").set_active(True)
    assert 'width="320" height="160"' in online._editor.body_html()

    left = next(w for w in descendants(popover) if isinstance(w, Gtk.ToggleButton) and w.get_tooltip_text() == "Izquierda")
    left.set_active(True)
    assert "float: left;" in online._editor.body_html()

    caption = next(w for w in descendants(popover)
                   if isinstance(w, Gtk.Entry) and w.get_placeholder_text() == "Pie de foto")
    caption.set_text("Mi pie")
    html = online._editor.body_html()
    assert 'class="tr-caption"' in html and "Mi pie" in html
    assert cached("p1").dirty

    remove = next(w for w in descendants(popover) if isinstance(w, Gtk.Button) and w.get_label() == "Quitar imagen")
    remove.emit("clicked")
    settle()
    assert "<img" not in online._editor.body_html()


def test_uploaded_image_keeps_its_local_preview_after_reloading_the_post(online, tmp_path):
    from bloguero.ui.rich_text import _ImageView

    image = tmp_path / "foto.png"
    image.write_bytes(_png(800, 400))
    select(online, "Borrador")
    rich = online._editor._rich_editor
    rich.buffer.place_cursor(rich.buffer.get_end_iter())
    online._upload_image(str(image))
    settle()
    html = online._editor.body_html()

    # Se vacía el registro de la sesión: la vista previa solo puede venir de la caché en disco.
    rich._local_images.clear()
    rich.set_html(html)
    settle()
    [view] = [w for w in descendants(rich.text_view) if isinstance(w, _ImageView)]
    assert any(isinstance(w, Gtk.Picture) for w in descendants(view))
    assert online._editor.body_html() == html


def test_image_stays_after_saving_the_draft(online, tmp_path):
    from bloguero.ui.rich_text import _ImageView

    image = tmp_path / "foto.png"
    image.write_bytes(_png(800, 400))
    select(online, "Borrador")
    rich = online._editor._rich_editor
    rich.buffer.place_cursor(rich.buffer.get_end_iter())
    online._upload_image(str(image))
    settle()
    before = online._editor.body_html()
    assert "<img" in before

    loads = []
    original = online._editor.load_post
    online._editor.load_post = lambda post: (loads.append(post.html), original(post))[1]
    click(online._editor, "Guardar borrador")
    settle()

    assert online._editor.body_html() == before, loads
    assert any(isinstance(w, _ImageView) for w in descendants(rich.text_view)), loads
    assert not loads, loads


def test_saving_does_not_load_another_post_into_the_editor(open_window, sign_in, blogger):
    """Al repoblar la lista tras guardar no debe cargarse en el editor otra entrada distinta."""
    for number in range(40):
        blogger.posts[f"x{number}"] = post(f"x{number}", f"Entrada {number:02d}")
    sign_in()
    window = open_window()
    select(window, "Borrador")
    loads = []
    original = window._editor.load_post
    window._editor.load_post = lambda item: (loads.append(item.title), original(item))[1]

    click(window._editor, "Guardar borrador")
    settle()

    assert not loads, loads
    assert window._editor.title() == "Borrador"
    assert window._current_post.id == "p1"


def test_task_list_can_be_created_and_ticked(online):
    select(online, "Borrador")
    rich = online._editor._rich_editor
    rich.buffer.set_text("Comprar pan")
    rich.buffer.place_cursor(rich.buffer.get_start_iter())

    rich._toggle_task_list()
    assert '<li>☐ Comprar pan</li>' in online._editor.body_html()

    # Un clic sobre la casilla la marca; otro, la desmarca.
    def click_box():
        rect = rich.text_view.get_iter_location(rich.buffer.get_start_iter())
        x, y = rich.text_view.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, rect.x + 2, rect.y + 2)
        assert rich._toggle_task_at(x, y)

    click_box()
    assert '<li>☑ Comprar pan</li>' in online._editor.body_html()
    click_box()
    assert '<li>☐ Comprar pan</li>' in online._editor.body_html()

    rich._toggle_task_list()   # al repetir, vuelve a texto normal
    assert online._editor.body_html() == "<p>Comprar pan</p>"
