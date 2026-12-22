"""Editor de texto enriquecido para Gtk.TextView, serializable a HTML.

Solo depende de Gtk/Pango: RichTextEditor es un Gtk.Box con barra de
herramientas + TextView, con get_html()/set_html() para convertir el
contenido desde/hacia el HTML que espera la API de Blogger. Pensado para
poder copiarse tal cual a otro proyecto (p. ej. telegraph-writer).
"""

from __future__ import annotations

import html as html_lib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from gettext import gettext as _
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urlparse

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango

log = logging.getLogger(__name__)

OBJ_REPLACEMENT_CHAR = "\ufffc"
_IMAGE_MAX_WIDTH = 700  # ancho máximo de la vista previa en el editor
_IMAGE_DEFAULT_WIDTH = 640  # tamaño «Grande» de Blogger: el de una imagen nueva más ancha que esto
ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT = "left", "center", "right"
_ALIGN_TAGS = {ALIGN_CENTER: "align-center", ALIGN_RIGHT: "align-right"}


@dataclass
class ImageInfo:
    """Datos de una imagen insertada (se guardan en el ancla del TextBuffer)."""

    src: str
    alt: str = ""
    width: int | None = None  # ancho en píxeles; None = tamaño original
    aspect: float | None = None  # alto / ancho, si se conoce
    align: str | None = None  # left | center | right; None = sin alinear (imagen «suelta» en un párrafo)
    caption: str = ""

    @property
    def height(self) -> int | None:
        if self.width and self.aspect:
            return max(1, round(self.width * self.aspect))
        return None

# --- Nombres de tag "simples" (sin parámetros variables) -------------------

BOLD = "bold"
ITALIC = "italic"
UNDERLINE = "underline"
STRIKETHROUGH = "strike"
CODE = "code"
H1 = "h1"
H2 = "h2"
QUOTE = "quote"
BULLET = "bullet"
NUMBERED = "numbered"
TASK = "task"

# Marcas de la lista de tareas. Van en el propio texto (no son casillas HTML), para que se vean igual en
# cualquier tema de Blogger.
TASK_OPEN, TASK_DONE = "☐", "☑"

_BLOCK_TAGS = (H1, H2, QUOTE, BULLET, NUMBERED, TASK)
_INLINE_TAGS = (BOLD, ITALIC, UNDERLINE, STRIKETHROUGH, CODE)

_LINK_COLOR = Gdk.RGBA()
_LINK_COLOR.parse("#2563eb")


def _setup_tags(buffer: Gtk.TextBuffer) -> None:
    table = buffer.get_tag_table()
    if table.lookup(BOLD) is not None:
        return  # ya configurado para este buffer

    buffer.create_tag(BOLD, weight=Pango.Weight.BOLD)
    buffer.create_tag(ITALIC, style=Pango.Style.ITALIC)
    buffer.create_tag(UNDERLINE, underline=Pango.Underline.SINGLE)
    buffer.create_tag(STRIKETHROUGH, strikethrough=True)
    buffer.create_tag(CODE, family="monospace", background_rgba=_mix_bg(buffer))
    buffer.create_tag(H1, weight=Pango.Weight.BOLD, scale=1.8, pixels_above_lines=6, pixels_below_lines=4)
    buffer.create_tag(H2, weight=Pango.Weight.BOLD, scale=1.4, pixels_above_lines=4, pixels_below_lines=3)
    buffer.create_tag(QUOTE, style=Pango.Style.ITALIC, left_margin=24, foreground="#9a9996")
    buffer.create_tag(BULLET, left_margin=24)
    buffer.create_tag(NUMBERED, left_margin=24)
    buffer.create_tag(TASK, left_margin=24)
    buffer.create_tag(_ALIGN_TAGS[ALIGN_CENTER], justification=Gtk.Justification.CENTER)
    buffer.create_tag(_ALIGN_TAGS[ALIGN_RIGHT], justification=Gtk.Justification.RIGHT)


def _mix_bg(buffer: Gtk.TextBuffer) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    rgba.parse("#80808040")
    return rgba


def _link_tag(buffer: Gtk.TextBuffer, url: str) -> Gtk.TextTag:
    """Crea (o reutiliza) un tag de enlace para `url`, guardando la URL en el propio tag."""
    name = f"link::{url}"
    table = buffer.get_tag_table()
    tag = table.lookup(name)
    if tag is None:
        tag = buffer.create_tag(name, foreground_rgba=_LINK_COLOR, underline=Pango.Underline.SINGLE)
        tag.href = url
    return tag


class RichTextEditor(Gtk.Box):
    """Caja con barra de formato + TextView enriquecido."""

    def __init__(
        self,
        on_changed: Callable[[], None] = lambda: None,
        on_insert_image: Callable[[], None] | None = None,
        image_path: Callable[[str], str | None] = lambda _src: None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._on_changed = on_changed
        self._image_path = image_path  # vista previa local de una imagen ya subida, si la hay
        self._on_insert_image = on_insert_image
        self._local_images: dict[str, str] = {}
        self._image_button: Gtk.Button | None = None
        self._upload_status: Gtk.Box | None = None
        self._upload_spinner: Gtk.Spinner | None = None

        self.text_view = Gtk.TextView(
            vexpand=True,
            wrap_mode=Gtk.WrapMode.WORD,
            top_margin=8,
            bottom_margin=8,
            left_margin=8,
            right_margin=8,
        )
        self.buffer = self.text_view.get_buffer()
        _setup_tags(self.buffer)
        self.buffer.connect("changed", lambda _b: self._on_changed())
        # Aplicar o quitar formato no emite «changed». Con connect_after se avisa cuando la etiqueta ya
        # está puesta o quitada.
        for signal in ("apply-tag", "remove-tag"):
            self.buffer.connect_after(signal, lambda *_args: self._on_changed())

        task_click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        task_click.connect("released", lambda _g, _n, x, y: self._toggle_task_at(x, y))
        self.text_view.add_controller(task_click)

        self.append(self._build_toolbar())

        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(self.text_view)
        self.append(scroller)

    def _build_toolbar(self) -> Gtk.Widget:
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        toolbar.add_css_class("toolbar")

        simple_buttons = [
            ("format-text-bold-symbolic", _("Negrita"), lambda: self._toggle_inline(BOLD)),
            ("format-text-italic-symbolic", _("Cursiva"), lambda: self._toggle_inline(ITALIC)),
            ("format-text-underline-symbolic", _("Subrayado"), lambda: self._toggle_inline(UNDERLINE)),
            ("format-text-strikethrough-symbolic", _("Tachado"), lambda: self._toggle_inline(STRIKETHROUGH)),
        ]
        for icon_name, tooltip, action in simple_buttons:
            toolbar.append(self._make_button(icon_name, None, tooltip, action))

        toolbar.append(self._make_button(None, "H", _("Título: H1 / H2 / normal"), self._cycle_heading))
        toolbar.append(
            self._make_button(
                "view-list-bullet-symbolic", None, _("Lista con viñetas"), self._toggle_bullet_list
            )
        )
        toolbar.append(
            self._make_button(
                "view-list-ordered-symbolic", None, _("Lista numerada"), self._toggle_numbered_list
            )
        )
        toolbar.append(
            self._make_button(
                "format-indent-more-symbolic", None, _("Cita"), lambda: self._toggle_block(QUOTE)
            )
        )
        toolbar.append(
            self._make_button(
                "selection-mode-symbolic", None, _("Lista de tareas"), self._toggle_task_list,
            )
        )
        toolbar.append(
            self._make_button("utilities-terminal-symbolic", None, _("Código"), lambda: self._toggle_inline(CODE))
        )
        toolbar.append(self._make_button("insert-link-symbolic", None, _("Enlace"), self._apply_link))

        toolbar.append(
            self._make_button(
                "xapp-format-text-highlight-symbolic", None, _("Color de texto"), self._pick_color
            )
        )

        if self._on_insert_image is not None:
            self._image_button = self._make_button(
                "insert-image-symbolic", None, _("Insertar imagen"), self._on_insert_image
            )
            toolbar.append(self._image_button)

            self._upload_status = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL,
                spacing=4,
                margin_start=8,
            )
            self._upload_spinner = Gtk.Spinner()
            self._upload_status.append(self._upload_spinner)
            upload_label = Gtk.Label(label=_("Subiendo imagen…"))
            upload_label.add_css_class("dim-label")
            self._upload_status.append(upload_label)
            self._upload_status.set_visible(False)
            toolbar.append(self._upload_status)

        return toolbar

    def _make_button(self, icon_name: str | None, label: str | None, tooltip: str, action) -> Gtk.Button:
        button = Gtk.Button(icon_name=icon_name) if icon_name else Gtk.Button(label=label)
        button.add_css_class("flat")
        button.set_tooltip_text(tooltip)
        button.connect("clicked", lambda _btn: action())
        return button

    # --- Formato ------------------------------------------------------

    def _toggle_inline(self, tag_name: str) -> None:
        bounds = self.buffer.get_selection_bounds()
        if not bounds:
            return
        start, end = bounds
        tag = self.buffer.get_tag_table().lookup(tag_name)
        if start.has_tag(tag):
            self.buffer.remove_tag(tag, start, end)
        else:
            self.buffer.apply_tag(tag, start, end)
        self.text_view.grab_focus()

    def _line_bounds(self) -> tuple[Gtk.TextIter, Gtk.TextIter]:
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            start, end = bounds
        else:
            it = self.buffer.get_iter_at_mark(self.buffer.get_insert())
            start, end = it.copy(), it.copy()
        start = self.buffer.get_iter_at_offset(start.get_offset())
        start.set_line_offset(0)
        end = self.buffer.get_iter_at_offset(end.get_offset())
        if not end.ends_line():
            end.forward_to_line_end()
        return start, end

    def _toggle_block(self, tag_name: str) -> None:
        start, end = self._line_bounds()
        table = self.buffer.get_tag_table()
        tag = table.lookup(tag_name)
        already = start.has_tag(tag)
        for other in _BLOCK_TAGS:
            self.buffer.remove_tag(table.lookup(other), start, end)
        if not already:
            self.buffer.apply_tag(tag, start, end)
        self.text_view.grab_focus()

    def _cycle_heading(self) -> None:
        start, end = self._line_bounds()
        table = self.buffer.get_tag_table()
        h1, h2 = table.lookup(H1), table.lookup(H2)
        if start.has_tag(h1):
            self.buffer.remove_tag(h1, start, end)
            self.buffer.apply_tag(h2, start, end)
        elif start.has_tag(h2):
            self.buffer.remove_tag(h2, start, end)
        else:
            self.buffer.apply_tag(h1, start, end)
        self.text_view.grab_focus()

    def _toggle_bullet_list(self) -> None:
        self._toggle_list(BULLET, marker="• ")

    def _toggle_numbered_list(self) -> None:
        self._toggle_list(NUMBERED, marker=None)

    def _toggle_task_list(self) -> None:
        self._toggle_list(TASK, marker=f"{TASK_OPEN} ")

    def _toggle_task_at(self, x: float, y: float) -> bool:
        """Marca o desmarca la tarea cuya casilla está en (x, y) de la vista. Devuelve si hubo una."""
        bx, by = self.text_view.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, round(x), round(y))
        found, it = self.text_view.get_iter_at_location(bx, by)
        if not found:
            return False
        line_start = it.copy()
        line_start.set_line_offset(0)
        task = self.buffer.get_tag_table().lookup(TASK)
        mark = line_start.get_char()
        if not line_start.has_tag(task) or mark not in (TASK_OPEN, TASK_DONE):
            return False
        box = self.text_view.get_iter_location(line_start)
        if not box.x <= bx <= box.x + box.width * 2:  # solo si se pulsa sobre la propia casilla
            return False
        end = line_start.copy()
        end.forward_char()
        offset = line_start.get_offset()
        new_mark = TASK_OPEN if mark == TASK_DONE else TASK_DONE
        self.buffer.begin_user_action()
        self.buffer.delete(line_start, end)
        self.buffer.insert(self.buffer.get_iter_at_offset(offset), new_mark)
        # El carácter nuevo no hereda la etiqueta de bloque: se la ponemos.
        self.buffer.apply_tag(
            task, self.buffer.get_iter_at_offset(offset), self.buffer.get_iter_at_offset(offset + 1)
        )
        self.buffer.end_user_action()
        return True

    def _toggle_list(self, tag_name: str, marker: str | None) -> None:
        start, end = self._line_bounds()
        table = self.buffer.get_tag_table()
        tag = table.lookup(tag_name)

        if start.has_tag(tag):
            # Quitar: desetiqueta y borra los marcadores de cada línea
            text = self.buffer.get_text(start, end, True)
            lines = text.split("\n")
            new_lines = [_strip_list_marker(line) for line in lines]
            start_off = start.get_offset()
            self.buffer.begin_user_action()
            self.buffer.delete(start, end)
            self.buffer.insert(self.buffer.get_iter_at_offset(start_off), "\n".join(new_lines))
            self.buffer.end_user_action()
            self.text_view.grab_focus()
            return

        text = self.buffer.get_text(start, end, True)
        lines = text.split("\n")
        new_lines = []
        for i, line in enumerate(lines):
            plain = _strip_list_marker(line)
            prefix = marker if marker else f"{i + 1}. "
            new_lines.append(f"{prefix}{plain}" if plain else line)
        new_text = "\n".join(new_lines)

        start_off = start.get_offset()
        self.buffer.begin_user_action()
        self.buffer.delete(start, end)
        self.buffer.insert(self.buffer.get_iter_at_offset(start_off), new_text)
        new_end = self.buffer.get_iter_at_offset(start_off + len(new_text))
        self.buffer.apply_tag(tag, self.buffer.get_iter_at_offset(start_off), new_end)
        self.buffer.end_user_action()
        self.text_view.grab_focus()

    def _apply_link(self) -> None:
        bounds = self.buffer.get_selection_bounds()
        if not bounds:
            return
        start_off, end_off = bounds[0].get_offset(), bounds[1].get_offset()

        box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=6,
            margin_top=8,
            margin_bottom=8,
            margin_start=8,
            margin_end=8,
        )
        entry = Gtk.Entry(placeholder_text="https://ejemplo.com", text="https://", width_chars=28)
        box.append(entry)
        insert_btn = Gtk.Button(label=_("Insertar"))
        box.append(insert_btn)

        popover = Gtk.Popover()
        popover.set_child(box)
        popover.set_parent(self.text_view)

        def on_insert(*_args) -> None:
            url = entry.get_text().strip()
            popover.popdown()
            if not url:
                return
            tag = _link_tag(self.buffer, url)
            self.buffer.apply_tag(
                tag, self.buffer.get_iter_at_offset(start_off), self.buffer.get_iter_at_offset(end_off)
            )
            self.text_view.grab_focus()

        insert_btn.connect("clicked", on_insert)
        entry.connect("activate", on_insert)
        popover.connect("closed", lambda _p: popover.unparent())

        popover.popup()
        entry.grab_focus()
        entry.select_region(8, -1)  # selecciona tras "https://" para escribir directamente

    def _pick_color(self) -> None:
        bounds = self.buffer.get_selection_bounds()
        if not bounds:
            return
        start_off, end_off = bounds[0].get_offset(), bounds[1].get_offset()
        dialog = Gtk.ColorDialog(with_alpha=False)
        dialog.choose_rgba(self.get_root(), None, None, self._on_color_chosen, start_off, end_off)

    def _on_color_chosen(self, dialog: Gtk.ColorDialog, result, start_off: int, end_off: int) -> None:
        try:
            rgba = dialog.choose_rgba_finish(result)
        except Exception:  # noqa: BLE001 - si se cancela o falla el selector de color, no se aplica nada
            return
        tag = self.buffer.create_tag(None, foreground_rgba=rgba)
        self.buffer.apply_tag(
            tag, self.buffer.get_iter_at_offset(start_off), self.buffer.get_iter_at_offset(end_off)
        )
        self.text_view.grab_focus()

    # --- Imágenes -------------------------------------------------------

    def set_image_uploading(self, uploading: bool) -> None:
        if self._image_button is not None:
            self._image_button.set_sensitive(not uploading)
        if self._upload_status is not None and self._upload_spinner is not None:
            self._upload_spinner.set_spinning(uploading)
            self._upload_status.set_visible(uploading)

    def insert_image(self, src: str, alt: str = "", local_path: str | None = None) -> None:
        if local_path:
            self._local_images[src] = local_path
        info = ImageInfo(src=src, alt=alt, align=ALIGN_CENTER)
        natural = _natural_size(local_path)
        if natural:
            info.aspect = natural[1] / natural[0]
            if natural[0] > _IMAGE_DEFAULT_WIDTH:
                info.width = _IMAGE_DEFAULT_WIDTH

        buffer = self.buffer
        buffer.begin_user_action()
        # La imagen va en su propia línea, para poder alinearla como en Blogger.
        if not buffer.get_iter_at_mark(buffer.get_insert()).starts_line():
            buffer.insert_at_cursor("\n")
        anchor = _create_image_anchor(buffer, buffer.get_iter_at_mark(buffer.get_insert()), info)
        if not buffer.get_iter_at_mark(buffer.get_insert()).ends_line():
            buffer.insert_at_cursor("\n")
        _set_align_tag(buffer, _anchor_offset(buffer, anchor), info.align)
        buffer.end_user_action()
        self._attach_image_widget(anchor, local_path=local_path)
        self.text_view.grab_focus()

    def _attach_image_widget(self, anchor: Gtk.TextChildAnchor, local_path: str | None = None) -> None:
        info = anchor.img
        view = _ImageView(info, local_path or self._local_images.get(info.src) or self._image_path(info.src))
        click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        # El TextView también atiende el clic (mueve el cursor) y, si reclama la secuencia antes, cancela la
        # del hijo: el menú nunca llegaba a abrirse. Se reclama aquí, que es el widget más profundo.
        click.connect("pressed", lambda gesture, *_args: gesture.set_state(Gtk.EventSequenceState.CLAIMED))
        click.connect("released", lambda _g, _n, x, y: self._edit_image(anchor, view, x, y))
        view.add_controller(click)
        self.text_view.add_child_at_anchor(view, anchor)

    def _edit_image(self, anchor: Gtk.TextChildAnchor, view: _ImageView, x: float = 0, y: float = 0) -> None:
        # El popover cuelga del TextView, no de la imagen, y apunta al punto donde se hizo clic.
        # Colgado de la imagen se movía y parpadeaba cada vez que un ajuste (tamaño, pie de foto) la
        # redimensionaba, y GTK avisaba de que pintaba un popover sin asignación. Y apuntando a toda la
        # imagen no cabía ni encima ni debajo cuando la imagen ocupaba el editor y no se abría.
        popover = self._build_image_popover(anchor, view)
        popover.set_parent(self.text_view)
        position = view.translate_coordinates(self.text_view, x, y)
        if position is not None:
            rect = Gdk.Rectangle()
            rect.x, rect.y, rect.width, rect.height = round(position[0]), round(position[1]), 1, 1
            popover.set_pointing_to(rect)
        popover.connect("closed", lambda _p: GLib.idle_add(popover.unparent))
        popover.popup()

    def _build_image_popover(self, anchor: Gtk.TextChildAnchor, view: _ImageView) -> Gtk.Popover:
        """Popover con tamaño, alineación, pie de foto y texto alternativo (como el de Blogger)."""
        info = anchor.img
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
            margin_top=10,
            margin_bottom=10,
            margin_start=10,
            margin_end=10,
        )

        def section(title: str, child: Gtk.Widget) -> None:
            label = Gtk.Label(label=title, xalign=0)
            label.add_css_class("heading")
            box.append(label)
            box.append(child)

        def set_width(width: int | None) -> None:
            info.width = width
            view.refresh()
            self._on_changed()

        def set_align(align: str) -> None:
            info.align = align
            _set_align_tag(self.buffer, _anchor_offset(self.buffer, anchor), align)
            self._on_changed()

        # Los tamaños que ofrece Blogger (ancho en píxeles); None es el original.
        sizes = [(_("Pequeña"), 320), (_("Grande"), 640), (_("Extra grande"), 1024), (_("Original"), None)]
        size_row = _toggle_row(sizes, info.width, set_width)
        natural = view.natural_width
        for button, (_label, width) in zip(_row_buttons(size_row), sizes, strict=True):
            if natural and width and width > natural:
                button.set_sensitive(False)  # no se amplía por encima del original
        section(_("Tamaño"), size_row)

        aligns = [
            ("format-justify-left-symbolic", ALIGN_LEFT, _("Izquierda")),
            ("format-justify-center-symbolic", ALIGN_CENTER, _("Centro")),
            ("format-justify-right-symbolic", ALIGN_RIGHT, _("Derecha")),
        ]
        section(
            _("Alineación"),
            _toggle_row(
                [(icon, value) for icon, value, _tip in aligns],
                info.align,
                set_align,
                icons=True,
                tooltips=[tip for _icon, _value, tip in aligns],
            ),
        )

        caption = Gtk.Entry(text=info.caption, placeholder_text=_("Pie de foto"), width_chars=30)

        def caption_changed(entry: Gtk.Entry) -> None:
            info.caption = entry.get_text().strip()
            view.refresh()
            self._on_changed()

        caption.connect("changed", caption_changed)
        section(_("Pie de foto"), caption)

        alt = Gtk.Entry(text=info.alt, placeholder_text=_("Texto alternativo"), width_chars=30)

        def alt_changed(entry: Gtk.Entry) -> None:
            info.alt = entry.get_text()
            self._on_changed()

        alt.connect("changed", alt_changed)
        section(_("Texto alternativo"), alt)

        remove = Gtk.Button(label=_("Quitar imagen"))
        remove.add_css_class("destructive-action")
        box.append(remove)

        popover = Gtk.Popover()
        popover.set_child(box)

        def on_remove(*_args) -> None:
            popover.popdown()
            offset = _anchor_offset(self.buffer, anchor)
            self.buffer.delete(
                self.buffer.get_iter_at_offset(offset), self.buffer.get_iter_at_offset(offset + 1)
            )

        remove.connect("clicked", on_remove)
        return popover

    # --- Contenido ------------------------------------------------------

    def get_html(self) -> str:
        return buffer_to_html(self.buffer)

    def set_html(self, html: str) -> None:
        html_to_buffer(
            self.buffer,
            html,
            on_image=self._attach_image_widget,
        )

    def clear(self) -> None:
        self.buffer.set_text("")


def _create_image_anchor(buffer: Gtk.TextBuffer, location: Gtk.TextIter, info: ImageInfo) -> Gtk.TextChildAnchor:
    anchor = buffer.create_child_anchor(location)
    anchor.img = info
    return anchor


def _anchor_offset(buffer: Gtk.TextBuffer, anchor: Gtk.TextChildAnchor) -> int:
    """Posición (en caracteres) del ancla en el buffer."""
    start, end = buffer.get_bounds()
    for offset, char in enumerate(buffer.get_slice(start, end, True)):
        if char == OBJ_REPLACEMENT_CHAR and buffer.get_iter_at_offset(offset).get_child_anchor() == anchor:
            return offset
    raise ValueError("ancla fuera del buffer")


def _set_align_tag(buffer: Gtk.TextBuffer, offset: int, align: str | None) -> None:
    """Centra o alinea a la derecha la línea de la imagen. La izquierda es lo normal."""
    table = buffer.get_tag_table()
    start = buffer.get_iter_at_offset(offset)
    end = buffer.get_iter_at_offset(offset + 1)
    for name in _ALIGN_TAGS.values():
        buffer.remove_tag(table.lookup(name), start, end)
    if align in _ALIGN_TAGS:
        buffer.apply_tag(table.lookup(_ALIGN_TAGS[align]), start, end)


def _natural_size(path: str | None) -> tuple[int, int] | None:
    if not path:
        return None
    try:
        texture = Gdk.Texture.new_from_filename(path)
    except GLib.Error:
        log.debug("No se pudo cargar la vista previa local %s", path, exc_info=True)
        return None
    if texture.get_width() > 0 and texture.get_height() > 0:
        return texture.get_width(), texture.get_height()
    return None


def _short_image_label(src: str, alt: str) -> str:
    if alt:
        return alt
    name = PurePosixPath(urlparse(src).path).name
    if name:
        return name
    return src


def _toggle_row(options, current, on_select, icons: bool = False, tooltips=None) -> Gtk.Box:
    """Fila de botones enlazados de selección única. `options` es una lista de (texto o icono, valor)."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    row.add_css_class("linked")
    first: Gtk.ToggleButton | None = None
    for index, (label, value) in enumerate(options):
        button = Gtk.ToggleButton(icon_name=label) if icons else Gtk.ToggleButton(label=label)
        if tooltips:
            button.set_tooltip_text(tooltips[index])
        if first is None:
            first = button
        else:
            button.set_group(first)
        button.set_active(value == current)
        button.connect("toggled", lambda b, v=value: on_select(v) if b.get_active() else None)
        row.append(button)
    return row


def _row_buttons(row: Gtk.Box) -> list[Gtk.Widget]:
    buttons = []
    child = row.get_first_child()
    while child is not None:
        buttons.append(child)
        child = child.get_next_sibling()
    return buttons


class _ImageView(Gtk.Box):
    """Vista de una imagen en el editor: la imagen (o un marcador) y su pie de foto."""

    def __init__(self, info: ImageInfo, local_path: str | None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.info = info
        self._natural = _natural_size(local_path)
        if self._natural and info.aspect is None:
            info.aspect = self._natural[1] / self._natural[0]
        self._picture: Gtk.Picture | None = None
        hint = _("Haz clic para ajustar la imagen")
        self.set_tooltip_text(f"{info.src}\n{hint}")

        if self._natural:
            self._picture = Gtk.Picture.new_for_paintable(Gdk.Texture.new_from_filename(local_path))
            self._picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            self._picture.set_can_shrink(True)
            self.append(self._picture)
        else:
            self.append(self._placeholder())

        self._caption = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=60)
        self._caption.add_css_class("dim-label")
        self._caption.add_css_class("caption")
        self.append(self._caption)
        self.refresh()

    @property
    def natural_width(self) -> int | None:
        return self._natural[0] if self._natural else None

    def _placeholder(self) -> Gtk.Widget:
        frame = Gtk.Frame()
        box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=6,
            margin_top=4,
            margin_bottom=4,
            margin_start=8,
            margin_end=8,
        )
        box.append(Gtk.Image.new_from_icon_name("image-x-generic-symbolic"))
        label = Gtk.Label(
            label=_("Imagen: {name}").format(name=_short_image_label(self.info.src, self.info.alt)),
            ellipsize=Pango.EllipsizeMode.END,
            width_chars=24,
            max_width_chars=48,
        )
        label.add_css_class("dim-label")
        box.append(label)
        frame.set_child(box)
        return frame

    def refresh(self) -> None:
        """Aplica el tamaño y el pie de foto actuales."""
        if self._picture is not None and self._natural:
            width = min(self.info.width or self._natural[0], _IMAGE_MAX_WIDTH)
            height = max(1, round(width * self._natural[1] / self._natural[0]))
            self._picture.set_size_request(width, height)
        self._caption.set_label(self.info.caption)
        self._caption.set_visible(bool(self.info.caption))


def _strip_list_marker(line: str) -> str:
    if line.startswith(("• ", f"{TASK_OPEN} ", f"{TASK_DONE} ")):
        return line[2:]
    stripped = line.lstrip("0123456789")
    if stripped.startswith(". ") and stripped != line:
        return stripped[2:]
    return line


# --- Serialización TextBuffer -> HTML --------------------------------------


_LIST_CLOSE = {"ul": "</ul>", "ol": "</ol>", "task": "</ul>"}
_TASK_LIST_OPEN = '<ul class="task-list" style="list-style: none; padding-left: 0;">'


def buffer_to_html(buffer: Gtk.TextBuffer) -> str:
    start, end = buffer.get_bounds()
    full_text = buffer.get_slice(start, end, True)
    lines = full_text.split("\n")

    blocks: list[str] = []
    line_offset = 0
    open_list: str | None = None  # "ul" | "ol" | "task" | None

    table = buffer.get_tag_table()
    h1, h2, quote, bullet, numbered, task = (
        table.lookup(n) for n in (H1, H2, QUOTE, BULLET, NUMBERED, TASK)
    )

    for line in lines:
        line_start = buffer.get_iter_at_offset(line_offset)
        line_end = buffer.get_iter_at_offset(line_offset + len(line))
        line_offset += len(line) + 1

        if not line.strip():
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            continue

        if line == OBJ_REPLACEMENT_CHAR and hasattr(line_start.get_child_anchor(), "img"):
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            blocks.append(_image_block_html(line_start.get_child_anchor().img, _href_of(line_start.get_tags())))
            continue

        inline_html = _inline_runs_to_html(buffer, line_start, line_end)

        if line_start.has_tag(h1):
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            blocks.append(f"<h1>{inline_html}</h1>")
        elif line_start.has_tag(h2):
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            blocks.append(f"<h2>{inline_html}</h2>")
        elif line_start.has_tag(quote):
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            blocks.append(f"<blockquote>{inline_html}</blockquote>")
        elif line_start.has_tag(bullet):
            if open_list != "ul":
                if open_list:
                    blocks.append(_LIST_CLOSE[open_list])
                blocks.append("<ul>")
                open_list = "ul"
            item_html = _inline_runs_to_html(buffer, line_start, line_end, skip_prefix="• ")
            blocks.append(f"<li>{item_html}</li>")
        elif line_start.has_tag(task):
            if open_list != "task":
                if open_list:
                    blocks.append(_LIST_CLOSE[open_list])
                blocks.append(_TASK_LIST_OPEN)
                open_list = "task"
            blocks.append(f"<li>{inline_html}</li>")
        elif line_start.has_tag(numbered):
            if open_list != "ol":
                if open_list:
                    blocks.append(_LIST_CLOSE[open_list])
                blocks.append("<ol>")
                open_list = "ol"
            item_html = _inline_runs_to_html(buffer, line_start, line_end, strip_numbered=True)
            blocks.append(f"<li>{item_html}</li>")
        else:
            if open_list:
                blocks.append(_LIST_CLOSE[open_list])
                open_list = None
            blocks.append(f"<p>{inline_html}</p>")

    if open_list:
        blocks.append(_LIST_CLOSE[open_list])

    return "\n".join(blocks)


def _inline_runs_to_html(
    buffer: Gtk.TextBuffer,
    start: Gtk.TextIter,
    end: Gtk.TextIter,
    skip_prefix: str | None = None,
    strip_numbered: bool = False,
) -> str:
    it = start.copy()
    pieces: list[str] = []
    skip_chars = len(skip_prefix) if skip_prefix else 0

    while it.compare(end) < 0:
        run_end = it.copy()
        run_end.forward_to_tag_toggle(None)
        if run_end.compare(end) > 0:
            run_end = end.copy()

        text = buffer.get_slice(it, run_end, True)

        if skip_chars:
            take = min(skip_chars, len(text))
            text = text[take:]
            skip_chars -= take
        if strip_numbered and text:
            stripped = text.lstrip("0123456789")
            if stripped.startswith(". ") and stripped != text:
                text = stripped[2:]
                strip_numbered = False

        if text:
            if OBJ_REPLACEMENT_CHAR in text:
                offset = it.get_offset()
                tags = it.get_tags()
                plain_start = 0
                for idx, ch in enumerate(text):
                    if ch == OBJ_REPLACEMENT_CHAR:
                        if idx > plain_start:
                            pieces.append(_wrap_inline(text[plain_start:idx], tags))
                        anchor = buffer.get_iter_at_offset(offset + idx).get_child_anchor()
                        if anchor is not None and hasattr(anchor, "img"):
                            pieces.append(_wrap_image(anchor.img, tags))
                        plain_start = idx + 1
                if plain_start < len(text):
                    pieces.append(_wrap_inline(text[plain_start:], tags))
            else:
                pieces.append(_wrap_inline(text, it.get_tags()))

        it = run_end

    return "".join(pieces)


def _href_of(tags: list[Gtk.TextTag]) -> str | None:
    for tag in tags:
        if hasattr(tag, "href"):
            return tag.href
    return None


def _img_tag(info: ImageInfo, style: str = "") -> str:
    attrs = f'src="{html_lib.escape(info.src, quote=True)}"'
    if info.alt:
        attrs += f' alt="{html_lib.escape(info.alt, quote=True)}"'
    if info.width:
        attrs += f' width="{info.width}"'
        if info.height:
            attrs += f' height="{info.height}"'
    if style:
        attrs += f' style="{style}"'
    return f"<img {attrs}>"


def _wrap_image(info: ImageInfo, tags: list[Gtk.TextTag]) -> str:
    """Imagen dentro de una línea con más contenido: sin alineación ni pie de foto."""
    result = _img_tag(info)
    href = _href_of(tags)
    if href:
        result = f'<a href="{html_lib.escape(href, quote=True)}">{result}</a>'
    return result


# Estilos que usa Blogger: el centrado va en el contenedor; izquierda y derecha, con float.
_FLOAT_STYLES = {
    ALIGN_LEFT: "clear: left; float: left; margin-bottom: 1em; margin-right: 1em;",
    ALIGN_RIGHT: "clear: right; float: right; margin-bottom: 1em; margin-left: 1em;",
}
_CAPTION_STYLES = {
    ALIGN_CENTER: "margin-left: auto; margin-right: auto; text-align: center;",
    ALIGN_LEFT: "float: left; margin-right: 1em; text-align: left;",
    ALIGN_RIGHT: "float: right; margin-left: 1em; text-align: right;",
}


def _image_block_html(info: ImageInfo, href: str | None) -> str:
    """Imagen que ocupa su propia línea, con la alineación y el pie de foto que tenga."""
    link = f'<a href="{html_lib.escape(href, quote=True)}"' if href else None

    if info.caption:
        align = info.align or ALIGN_CENTER
        image = _img_tag(info)
        if link:
            image = f"{link}>{image}</a>"
        text_align = f"text-align: {align};"
        return (
            f'<table align="{align}" cellpadding="0" cellspacing="0" class="tr-caption-container" '
            f'style="{_CAPTION_STYLES[align]}"><tbody>'
            f'<tr><td style="{text_align}">{image}</td></tr>'
            f'<tr><td class="tr-caption" style="{text_align}">{html_lib.escape(info.caption)}</td></tr>'
            "</tbody></table>"
        )

    if info.align is None:
        image = _img_tag(info)
        if link:
            image = f"{link}>{image}</a>"
        return f"<p>{image}</p>"

    float_style = _FLOAT_STYLES.get(info.align)
    if link:
        style = f' style="{float_style}"' if float_style else ""
        image = f"{link}{style}>{_img_tag(info)}</a>"
    else:
        image = _img_tag(info, float_style or "")
    container = "clear: both; text-align: center;" if info.align == ALIGN_CENTER else "clear: both;"
    return f'<div class="separator" style="{container}">{image}</div>'


def _wrap_inline(text: str, tags: list[Gtk.TextTag]) -> str:
    escaped = html_lib.escape(text)
    href = None
    color = None
    bold = italic = underline = strike = code = False

    for tag in tags:
        name = tag.get_property("name")
        if hasattr(tag, "href"):
            href = tag.href
        elif name == BOLD:
            bold = True
        elif name == ITALIC:
            italic = True
        elif name == UNDERLINE:
            underline = True
        elif name == STRIKETHROUGH:
            strike = True
        elif name == CODE:
            code = True
        elif name is None:
            rgba = tag.get_property("foreground-rgba")
            if rgba is not None:
                color = f"#{round(rgba.red * 255):02x}{round(rgba.green * 255):02x}{round(rgba.blue * 255):02x}"

    result = escaped
    if code:
        result = f"<code>{result}</code>"
    if strike:
        result = f"<s>{result}</s>"
    if underline:
        result = f"<u>{result}</u>"
    if italic:
        result = f"<em>{result}</em>"
    if bold:
        result = f"<strong>{result}</strong>"
    if color:
        result = f'<span style="color:{color}">{result}</span>'
    if href:
        result = f'<a href="{html_lib.escape(href, quote=True)}">{result}</a>'
    return result


# --- Parseo HTML -> TextBuffer ----------------------------------------------


class _HTMLToBuffer(HTMLParser):
    def __init__(
        self,
        buffer: Gtk.TextBuffer,
        on_image: Callable[[Gtk.TextChildAnchor], None] | None = None,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.buffer = buffer
        self.table = buffer.get_tag_table()
        self._on_image = on_image
        self._inline_stack: list[str] = []
        self._href_stack: list[str] = []
        self._color_stack: list[str | None] = []
        self._block: str | None = None
        self._list_kind: str | None = None  # "ul" | "ol"
        self._list_index = 0
        self._pending_newline = False
        self._align_stack: list[tuple[str, str | None]] = []  # (etiqueta, alineación) de div, p y a abiertos
        self._caption_table: dict | None = None  # tabla de imagen con pie de foto de Blogger, abierta
        self._in_caption = False

    def _insert_image(self, info: ImageInfo, href: str | None) -> None:
        if self._pending_newline:
            self.buffer.insert(self.buffer.get_end_iter(), "\n")
            self._pending_newline = False

        start_offset = self.buffer.get_end_iter().get_offset()
        anchor = _create_image_anchor(self.buffer, self.buffer.get_end_iter(), info)
        if href:
            tag = _link_tag(self.buffer, href)
            self.buffer.apply_tag(
                tag,
                self.buffer.get_iter_at_offset(start_offset),
                self.buffer.get_end_iter(),
            )
        _set_align_tag(self.buffer, start_offset, info.align)
        if self._on_image is not None:
            self._on_image(anchor)

    def _read_image(self, attrs: dict[str, str | None]) -> ImageInfo | None:
        src = (attrs.get("src") or "").strip()
        if not src:
            return None
        info = ImageInfo(src=src, alt=attrs.get("alt") or "")
        width, height = _pixels(attrs.get("width")), _pixels(attrs.get("height"))
        if width:
            info.width = width
            if height:
                info.aspect = height / width
        # La alineación: la del propio <img>, la de la tabla con pie de foto o la del contenedor más cercano.
        info.align = _align_from_style(attrs.get("style"))
        if info.align is None and self._caption_table is not None:
            info.align = self._caption_table["align"]
        if info.align is None:
            info.align = next((a for _t, a in reversed(self._align_stack) if a), None)
        return info

    def _insert(self, text: str) -> None:
        if not text:
            return
        if self._pending_newline:
            self.buffer.insert(self.buffer.get_end_iter(), "\n")
            self._pending_newline = False

        tag_names = list(self._inline_stack)
        start_offset = self.buffer.get_end_iter().get_offset()
        self.buffer.insert(self.buffer.get_end_iter(), text)
        start_it = self.buffer.get_iter_at_offset(start_offset)
        end_it = self.buffer.get_end_iter()

        for name in tag_names:
            tag = self.table.lookup(name)
            if tag:
                self.buffer.apply_tag(tag, start_it, end_it)
        if self._href_stack:
            tag = _link_tag(self.buffer, self._href_stack[-1])
            self.buffer.apply_tag(tag, start_it, end_it)
        active_color = next((c for c in reversed(self._color_stack) if c), None)
        if active_color:
            rgba = Gdk.RGBA()
            if rgba.parse(active_color):
                color_tag = self.buffer.create_tag(None, foreground_rgba=rgba)
                self.buffer.apply_tag(color_tag, start_it, end_it)
        if self._block in (H1, H2, QUOTE, BULLET, NUMBERED, TASK):
            tag = self.table.lookup(self._block)
            self.buffer.apply_tag(tag, start_it, end_it)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = (attr_map.get("class") or "").split()
        if tag in ("div", "p", "a"):
            self._align_stack.append((tag, _align_from_style(attr_map.get("style"))))
        if tag == "div" and "separator" in classes:
            self._start_block(None)
        elif tag == "table" and "tr-caption-container" in classes:
            self._start_block(None)
            align = (attr_map.get("align") or "").lower()
            self._caption_table = {
                "align": align if align in (ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT) else ALIGN_CENTER,
                "info": None,
                "href": None,
                "caption": [],
            }
        elif tag == "td" and "tr-caption" in classes and self._caption_table is not None:
            self._in_caption = True

        if tag in ("strong", "b"):
            self._inline_stack.append(BOLD)
        elif tag in ("em", "i"):
            self._inline_stack.append(ITALIC)
        elif tag == "u":
            self._inline_stack.append(UNDERLINE)
        elif tag in ("s", "strike", "del"):
            self._inline_stack.append(STRIKETHROUGH)
        elif tag == "code":
            self._inline_stack.append(CODE)
        elif tag == "a":
            href = dict(attrs).get("href", "")
            self._href_stack.append(href or "")
        elif tag == "span":
            style = dict(attrs).get("style", "") or ""
            color = None
            for part in style.split(";"):
                key, _, value = part.strip().partition(":")
                if key.strip() == "color":
                    color = value.strip()
            self._color_stack.append(color)
        elif tag == "h1":
            self._start_block(H1)
        elif tag == "h2":
            self._start_block(H2)
        elif tag == "blockquote":
            self._start_block(QUOTE)
        elif tag == "ul":
            self._list_kind = "task" if "task-list" in classes else "ul"
        elif tag == "ol":
            self._list_kind = "ol"
            self._list_index = 0
        elif tag == "li":
            if self._list_kind == "task":
                self._start_block(TASK)  # la marca ☐ / ☑ ya viene en el texto del elemento
            elif self._list_kind == "ol":
                self._list_index += 1
                self._start_block(NUMBERED)
                self._insert(f"{self._list_index}. ")
            else:
                self._start_block(BULLET)
                self._insert("• ")
        elif tag == "p":
            self._start_block(None)
        elif tag == "img":
            info = self._read_image(attr_map)
            href = self._href_stack[-1] if self._href_stack and self._href_stack[-1] else None
            if info is None:
                pass
            elif self._caption_table is not None:
                self._caption_table["info"], self._caption_table["href"] = info, href
            else:
                self._insert_image(info, href)
        elif tag == "br":
            self._pending_newline = True

    def _start_block(self, block: str | None) -> None:
        if self.buffer.get_end_iter().get_offset() > 0:
            self._pending_newline = True
        self._block = block

    def handle_endtag(self, tag: str) -> None:
        if tag in ("div", "p", "a"):
            for index in range(len(self._align_stack) - 1, -1, -1):
                if self._align_stack[index][0] == tag:
                    del self._align_stack[index]
                    break
        if tag == "td":
            self._in_caption = False
        elif tag == "table" and self._caption_table is not None:
            table, self._caption_table = self._caption_table, None
            if table["info"] is not None:
                table["info"].caption = " ".join("".join(table["caption"]).split())
                self._insert_image(table["info"], table["href"])

        if tag in ("strong", "b") and BOLD in self._inline_stack:
            self._inline_stack.remove(BOLD)
        elif tag in ("em", "i") and ITALIC in self._inline_stack:
            self._inline_stack.remove(ITALIC)
        elif tag == "u" and UNDERLINE in self._inline_stack:
            self._inline_stack.remove(UNDERLINE)
        elif tag in ("s", "strike", "del") and STRIKETHROUGH in self._inline_stack:
            self._inline_stack.remove(STRIKETHROUGH)
        elif tag == "code" and CODE in self._inline_stack:
            self._inline_stack.remove(CODE)
        elif tag == "a" and self._href_stack:
            self._href_stack.pop()
        elif tag == "span" and self._color_stack:
            self._color_stack.pop()
        elif tag in ("ul", "ol"):
            self._list_kind = None
        elif tag in ("h1", "h2", "blockquote", "li", "p"):
            self._block = None

    def handle_data(self, data: str) -> None:
        if self._in_caption and self._caption_table is not None:
            self._caption_table["caption"].append(data)
            return
        if data.strip() == "" and "\n" in data:
            return  # sangría/formato entre etiquetas, no contenido real
        self._insert(data)


def _pixels(value: str | None) -> int | None:
    digits = (value or "").strip().removesuffix("px")
    return int(digits) if digits.isdigit() and int(digits) > 0 else None


def _align_from_style(style: str | None) -> str | None:
    """Alineación que indica un atributo `style`: float izquierda o derecha, o text-align."""
    rules = {}
    for part in (style or "").split(";"):
        key, _sep, value = part.partition(":")
        rules[key.strip().lower()] = value.strip().lower()
    if rules.get("float") in (ALIGN_LEFT, ALIGN_RIGHT):
        return rules["float"]
    if rules.get("text-align") in (ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT):
        return rules["text-align"]
    return None


def html_to_buffer(
    buffer: Gtk.TextBuffer,
    html: str,
    on_image: Callable[[Gtk.TextChildAnchor], None] | None = None,
) -> None:
    _setup_tags(buffer)
    buffer.set_text("")
    parser = _HTMLToBuffer(buffer, on_image=on_image)
    parser.feed(html)
