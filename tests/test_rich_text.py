import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from bloguero.ui.rich_text import _setup_tags, buffer_to_html, html_to_buffer


def _roundtrip(html: str) -> str:
    buffer = Gtk.TextBuffer()
    _setup_tags(buffer)
    html_to_buffer(buffer, html)
    return buffer_to_html(buffer)


def test_bold_and_italic():
    assert _roundtrip("<p>Hola <strong>mundo</strong> y <em>cursiva</em></p>") == (
        "<p>Hola <strong>mundo</strong> y <em>cursiva</em></p>"
    )


def test_heading_and_quote():
    html = "<h1>Título</h1>\n<blockquote>cita</blockquote>"
    assert _roundtrip(html) == html


def test_lists():
    html = "<ul>\n<li>uno</li>\n<li>dos</li>\n</ul>\n<ol>\n<li>a</li>\n<li>b</li>\n</ol>"
    assert _roundtrip(html) == html


def test_link():
    html = '<p>Visita <a href="https://example.com">este sitio</a> ya</p>'
    assert _roundtrip(html) == html


def test_underline_strike_code():
    html = "<p><u>subrayado</u> <s>tachado</s> <code>código</code></p>"
    assert _roundtrip(html) == html


def test_color_span():
    html = '<p>Texto <span style="color:#ff0000">rojo</span> normal</p>'
    assert _roundtrip(html) == html


def test_empty():
    assert _roundtrip("") == ""


def test_image():
    html = '<p><img src="https://files.catbox.moe/abc.png"></p>'
    assert _roundtrip(html) == html


def test_image_with_alt_and_surrounding_text():
    html = '<p>Antes <strong><img src="https://example.com/a.jpg" alt="Foto"></strong> después</p>'
    expected = '<p>Antes <img src="https://example.com/a.jpg" alt="Foto"> después</p>'
    assert _roundtrip(html) == expected


def test_image_with_bold_text_in_same_run():
    html = '<p><strong>Antes <img src="https://example.com/a.jpg"> después</strong></p>'
    expected = '<p><strong>Antes </strong><img src="https://example.com/a.jpg"><strong> después</strong></p>'
    assert _roundtrip(html) == expected


def test_linked_image():
    html = '<p><a href="https://example.com"><img src="https://files.catbox.moe/abc.png" alt="Logo"></a></p>'
    assert _roundtrip(html) == html


def _image_infos(html: str):
    buffer = Gtk.TextBuffer()
    _setup_tags(buffer)
    html_to_buffer(buffer, html)
    start, end = buffer.get_bounds()
    text = buffer.get_slice(start, end, True)
    return [
        buffer.get_iter_at_offset(i).get_child_anchor().img for i, c in enumerate(text) if c == "\ufffc"
    ]


def test_centered_image_with_size():
    html = (
        '<div class="separator" style="clear: both; text-align: center;">'
        '<img src="https://x.test/a.png" alt="Foto" width="320" height="240"></div>'
    )
    assert _roundtrip(html) == html
    [info] = _image_infos(html)
    assert (info.align, info.width, info.height) == ("center", 320, 240)


def test_left_and_right_images_use_float():
    for align in ("left", "right"):
        html = _roundtrip(f'<div class="separator"><img src="https://x.test/a.png" style="float: {align};"></div>')
        assert f"float: {align};" in html
        assert _image_infos(html)[0].align == align
        assert _roundtrip(html) == html


def test_image_with_caption_uses_blogger_table():
    html = (
        '<table align="right" cellpadding="0" cellspacing="0" class="tr-caption-container" '
        'style="float: right; margin-left: 1em; text-align: right;"><tbody>'
        '<tr><td style="text-align: right;"><img src="https://x.test/a.png" width="640" height="480"></td></tr>'
        '<tr><td class="tr-caption" style="text-align: right;">Pie &amp; foto</td></tr>'
        "</tbody></table>"
    )
    assert _roundtrip(html) == html
    [info] = _image_infos(html)
    assert (info.align, info.caption, info.width) == ("right", "Pie & foto", 640)


def test_blogger_native_centered_image():
    html = (
        '<div class="separator" style="clear: both; text-align: center;">'
        '<a href="https://x.test/a.png" style="margin-left: 1em; margin-right: 1em;">'
        '<img border="0" src="https://x.test/a.png" width="320" height="213"></a></div>'
    )
    [info] = _image_infos(html)
    assert (info.align, info.width, info.height) == ("center", 320, 213)
    assert '<a href="https://x.test/a.png">' in _roundtrip(html)


def test_bare_image_is_not_aligned():
    [info] = _image_infos('<p><img src="https://x.test/a.png"></p>')
    assert info.align is None


def test_task_list_roundtrip():
    html = (
        '<ul class="task-list" style="list-style: none; padding-left: 0;">\n'
        "<li>☐ pendiente</li>\n<li>☑ hecha</li>\n</ul>\n<p>Fuera</p>"
    )
    assert _roundtrip(html) == html


def test_task_list_next_to_other_lists():
    html = (
        "<ul>\n<li>uno</li>\n</ul>\n"
        '<ul class="task-list" style="list-style: none; padding-left: 0;">\n<li>☐ tarea</li>\n</ul>\n'
        "<ol>\n<li>a</li>\n</ol>"
    )
    assert _roundtrip(html) == html
