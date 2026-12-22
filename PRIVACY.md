# Política de privacidad / Privacy Policy

## 🇪🇸 Español

Última actualización: 22 de diciembre de 2026.

Bloguero es una aplicación de escritorio de uso personal. No tiene servidor ni cuenta propios, y su autor
no recibe ningún dato de quien la usa. Solo se comunica con los servicios que tú usas desde ella.

## Qué datos trata

- **Tu cuenta de Google y tu blog.** Para listar, crear, editar, publicar y borrar entradas, la aplicación pide
  permiso para administrar tu cuenta de Blogger (el ámbito `https://www.googleapis.com/auth/blogger`). Solo se
  usa para eso.
- **Las entradas de tu blog**, que se guardan en una caché local para poder trabajar sin conexión.
- **Las imágenes** que eliges subir e insertar en una entrada.
- **Tus ajustes** (idioma y tema).

## Dónde se guardan

Todo queda en tu equipo:

- El **token de renovación** de Google, en el llavero del sistema (libsecret), nunca en disco en claro.
- Las **credenciales del cliente OAuth** que tú descargas de Google Cloud, en `~/.config/bloguero/client_secret.json`.
- La **caché** de blogs y entradas, en `~/.cache/bloguero/bloguero.db`.
- Una **copia reducida de cada imagen que subes**, en `~/.cache/bloguero/images/`, para mostrarla al reabrir la entrada sin descargarla de nuevo.
- Un **registro de errores**, en `~/.cache/bloguero/bloguero.log` (solo el tipo de error y su traza, sin el contenido de las entradas ni credenciales).
- Los **ajustes**, en `~/.config/bloguero/settings.json`.

## Con quién se comparten

Solo con los servicios que la aplicación usa cuando tú se lo pides:

- **Servicios de Google** (inicio de sesión y Blogger API), con tu propia cuenta y tu propio proyecto de Google Cloud.
- **[Catbox](https://catbox.moe/)** (`catbox.moe`): al subir una imagen se envía el archivo de la imagen (con un
  nombre neutro, no el local) y Catbox recibe tu dirección IP. Queda alojada en un servicio externo, accesible
  públicamente para quien tenga su enlace, fuera del control de la aplicación y sujeta a las condiciones de Catbox. Al abrir entradas que ya contienen imágenes externas no se
  descargan automáticamente; en el editor se muestra un marcador.

La aplicación no incluye analítica, telemetría ni publicidad, y no vende ni cede datos.

## Cómo borrar tus datos o retirar el acceso

- **Retirar el acceso:** en tu cuenta de Google, en *Seguridad* → *Tus conexiones a aplicaciones y servicios de
  terceros*, elimina Bloguero.
- **Borrar los datos locales:** elimina `~/.config/bloguero/` y `~/.cache/bloguero/`, y la entrada `bloguero`
  del llavero del sistema.
- **Imágenes subidas:** las imágenes subidas a Catbox se gestionan desde Catbox.
- Desinstalar la aplicación no borra esos datos por sí solo.

## Cambios en esta política

Si cambia, se actualizará este documento y la fecha de arriba; el historial está en el repositorio.

## Contacto

Jose Antonio Seguido Doblado · jose.antonio.seguido@gmail.com

---

## 🇺🇸 English

Last updated: December 22, 2026.

Bloguero is a desktop application for personal use. It has no server or account of its own, and its author
does not receive any data from the people who use it. It only talks to the services you use through it.

## What data it handles

- **Your Google account and your blog.** To list, create, edit, publish and delete posts, the application asks
  for permission to manage your Blogger account (the `https://www.googleapis.com/auth/blogger` scope). It is
  used for that only.
- **Your blog's posts**, which are stored in a local cache so you can work offline.
- **The images** you choose to upload and insert into a post.
- **Your settings** (language and theme).

## Where it is stored

Everything stays on your computer:

- The Google **refresh token**, in the system keyring (libsecret), never in clear text on disk.
- The **OAuth client credentials** that you download from Google Cloud, in `~/.config/bloguero/client_secret.json`.
- The **cache** of blogs and posts, in `~/.cache/bloguero/bloguero.db`.
- A **reduced copy of each image you upload**, in `~/.cache/bloguero/images/`, to show it when you reopen the post without downloading it again.
- An **error log**, in `~/.cache/bloguero/bloguero.log` (only the error type and its traceback, without the content of your posts or credentials).
- The **settings**, in `~/.config/bloguero/settings.json`.

## Who it is shared with

Only with the services the application uses when you ask it to:

- **Google services** (sign-in and the Blogger API), with your own account and your own Google Cloud project.
- **[Catbox](https://catbox.moe/)** (`catbox.moe`): when you upload an image, the image file is sent (under a neutral
  name, not the local one) and Catbox receives your IP address. It is hosted on an external service, publicly
  accessible to anyone with its link, outside the application's control and subject to Catbox's terms. When opening posts that already contain external images, they are not
  downloaded automatically; a placeholder is shown in the editor instead.

The application includes no analytics, telemetry or advertising, and it does not sell or give away data.

## How to delete your data or revoke access

- **Revoke access:** in your Google account, under *Security* → *Your connections to third-party apps and
  services*, remove Bloguero.
- **Delete the local data:** remove `~/.config/bloguero/` and `~/.cache/bloguero/`, and the `bloguero` entry
  from the system keyring.
- **Uploaded images:** images uploaded to Catbox are managed from Catbox.
- Uninstalling the application does not delete that data by itself.

## Changes to this policy

If it changes, this document and the date above will be updated; the history is in the repository.

## Contact

Jose Antonio Seguido Doblado · jose.antonio.seguido@gmail.com
