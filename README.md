<p align="center">
  <img src="src/bloguero/assets/bloguero.svg" alt="Logotipo de Bloguero" width="128">
</p>

<h1 align="center">Bloguero</h1>

<p align="center">
  <a href="https://github.com/seguidodoblado/bloguero/releases"><img src="https://img.shields.io/github/v/release/seguidodoblado/bloguero" alt="release"></a>
  <a href="https://github.com/seguidodoblado/bloguero/actions/workflows/ci.yml"><img src="https://github.com/seguidodoblado/bloguero/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/seguidodoblado/bloguero/actions/workflows/cd.yml"><img src="https://github.com/seguidodoblado/bloguero/actions/workflows/cd.yml/badge.svg" alt="CD"></a>
  <a href="https://github.com/seguidodoblado/bloguero/blob/main/COPYING"><img src="https://img.shields.io/github/license/seguidodoblado/bloguero" alt="license"></a>
  <a href="https://github.com/seguidodoblado/bloguero/commits/main/"><img src="https://img.shields.io/github/last-commit/seguidodoblado/bloguero" alt="last commit"></a>
  <a href="https://github.com/seguidodoblado/bloguero/commits/main/"><img src="https://img.shields.io/github/commit-activity/t/seguidodoblado/bloguero" alt="total commits"></a>
  <a href="https://github.com/seguidodoblado/bloguero/releases"><img src="https://img.shields.io/github/downloads/seguidodoblado/bloguero/total" alt="downloads"></a>
  <a href="https://github.com/seguidodoblado/bloguero/stargazers"><img src="https://img.shields.io/github/stars/seguidodoblado/bloguero?style=flat" alt="stars"></a>
  <a href="https://github.com/seguidodoblado/bloguero/issues"><img src="https://img.shields.io/github/issues/seguidodoblado/bloguero" alt="issues"></a>
  <a href="https://github.com/seguidodoblado/bloguero"><img src="https://img.shields.io/github/languages/top/seguidodoblado/bloguero" alt="language"></a>
  <a href="https://codetime.dev"><img alt="CodeTime Badge" src="https://shields.jannchie.com/endpoint?style=flat&color=0284c7&url=https%3A%2F%2Fcodetime.dev%2Fv3%2Fusers%2Fshield%3Fuid%3D36830"></a>
  <a href="https://wakatime.com/badge/github/seguidodoblado/bloguero"><img src="https://wakatime.com/badge/github/seguidodoblado/bloguero.svg" alt="wakatime"></a>
</p>

## 🇪🇸 Español

<p align="center">
  Cliente de escritorio para Blogger: gestiona tus entradas sin pasar por el navegador.
</p>

<p align="center">
  <img src="docs/screenshot.png" alt="Captura de Bloguero">
</p>

Aplicación de escritorio (GTK 4 + PyGObject), de uso personal: todo ocurre en tu equipo, con tu propia
cuenta de Google y tu propio proyecto en Google Cloud.

- **Inicia sesión con Google** (OAuth de escritorio) y elige entre los blogs de tu cuenta.
- **Lista y filtra** las entradas por estado: publicadas, borradores, programadas.
- **Crea, edita, publica y borra** entradas, y vuelve a pasar una publicada a borrador.
- **Editor enriquecido (WYSIWYG)** nativo en GTK: negrita, cursiva, subrayado, tachado, títulos,
  listas (con viñetas, numeradas y de tareas con casillas ☐/☑ que se marcan con un clic), cita, código,
  enlaces, color de texto e **imágenes** — sin depender de WebKit.
- **Subida de imágenes a [Catbox](https://catbox.moe/)** (JPG, JPEG, PNG y GIF, hasta 200 MB): al subir una
  imagen se inserta su etiqueta `<img>` con vista previa local, que se conserva en la caché para verla al
  reabrir la entrada; las demás imágenes externas se muestran como marcador sin descargarlas automáticamente. Al hacer clic en una imagen se ajusta, como en
  Blogger, su tamaño (pequeña, grande, extra grande u original), su alineación (izquierda, centro o derecha),
  el pie de foto y el texto alternativo. En el editor el texto no rodea a la imagen, pero sí en el blog.
- **Etiquetas** y **programación de publicación** (fecha y hora).
- **Caché local y trabajo sin conexión**: la lista carga al instante desde SQLite, los cambios sin
  guardar se conservan aunque cierres la app, y si una entrada cambió en Blogger mientras la editabas
  se te avisa antes de sobrescribirla.
- **Interfaz en español e inglés** (gettext), e **idioma y tema (claro/oscuro) configurables** desde
  Preferencias, siguiendo el tema del sistema por defecto. El menú de la cabecera da acceso a
  Preferencias y a la ventana «Acerca de» estándar de GNOME.

## Documentación

Toda la documentación —instalación, guía de uso, especificaciones técnicas, solución de problemas y más— está en
la **[wiki del proyecto](https://github.com/seguidodoblado/bloguero/wiki)** (español e inglés).

## Privacidad

Bloguero no tiene servidor ni cuenta propios y no recoge datos. Solo se comunica con los servicios de Google (tu cuenta de Blogger) y con [Catbox](https://catbox.moe/) cuando tú subes una imagen (las imágenes subidas quedan alojadas en ese servicio externo y sujetas a sus condiciones). Qué se guarda, dónde y con quién se comunica está en la **[política de privacidad](PRIVACY.md)**.

## Licencia

Este proyecto se distribuye bajo la GNU General Public License, versión 3 o posterior (ver `COPYING`).

---

## 🇺🇸 English

<p align="center"> 
Blogger desktop client: manage your posts without going through the browser.
</p>

<p align="center">
  <img src="docs/screenshot-en.png" alt="Bloguero screenshot">
</p>

Desktop application (GTK 4 + PyGObject), for personal use: everything happens on your computer, with your own
Google account and your own project in Google Cloud.

- **Sign in with Google** (desktop OAuth) and choose from the blogs in your account.
- **List and filter** entries by status: published, draft, scheduled.
- **Create, edit, publish and delete** entries, and convert a published one to draft again.
- **Rich editor (WYSIWYG)** native in GTK: bold, italic, underline, strikethrough, titles,
  lists (bulleted, numbered and task lists with ☐/☑ boxes you tick with a click), quote, code, links, text
  color and **images** — without depending on WebKit.
- **Image uploads to [Catbox](https://catbox.moe/)** (JPG, JPEG, PNG and GIF, up to 200 MB): uploading an
  image inserts its `<img>` tag with a local preview, kept in the cache so it shows when you reopen the post;
  other external images are shown as a placeholder without downloading them automatically. Clicking an image adjusts, as in Blogger, its size
  (small, large, extra large or original), alignment (left, center or right), caption and alt text. In the
  editor the text does not wrap around the image, but it does on the blog.
- **Tags** and **post schedule** (date and time).
- **Local cache and offline work**: List loads instantly from SQLite, changes without
save are preserved even if you close the app, and if a post changed in Blogger while you were editing it
You are warned before overwriting it.
- **Interface in Spanish and English** (gettext), and **language and theme (light/dark) configurable** from
Preferences, following the default system theme. The header menu gives access to
Preferences and the standard GNOME About window.

## Documentation

All documentation—installation, user guide, technical specifications, troubleshooting, and more—is in
the **[project wiki](https://github.com/seguidodoblado/bloguero/wiki)** (Spanish and English).

## Privacy

Bloguero has no server or account of its own and does not collect data. It only talks to Google services (your Blogger account) and to [Catbox](https://catbox.moe/) when you upload an image (uploaded images are hosted on that external service and subject to its terms). What is stored, where, and who it talks to is in the **[privacy policy](PRIVACY.md#-english)**.

## License

This project is distributed under the GNU General Public License, version 3 or later (see `COPYING`).
