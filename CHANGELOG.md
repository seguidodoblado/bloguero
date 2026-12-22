# Changelog

Todos los cambios relevantes de este proyecto se documentarán
en este archivo.

## [Unreleased]

## [0.2.0] - 2026-12-22

### Añadido

- **Imágenes en el editor**: se pueden subir a [Catbox](https://catbox.moe/) (JPG, JPEG, PNG o GIF, hasta 200 MB) e insertarlas en la entrada. Al hacer clic en una imagen se ajusta su tamaño (pequeña, grande, extra grande u original), alineación (izquierda, centro o derecha), pie de foto y texto alternativo, con un popover reutilizable. Se guarda una vista previa local reducida en la caché para mostrarla al reabrir la entrada sin descargarla de nuevo; las imágenes externas que no se subieron desde la app se muestran como marcador.
- **Listas de tareas** (☐/☑, que se marcan con un clic) en el editor enriquecido, guardadas como `<ul class="task-list">` sin casillas HTML para que se vean igual en cualquier tema de Blogger.

### Cambiado

- El botón de código del editor usa el icono de terminal.

### Corregido

- Tras guardar una entrada, repoblar la lista podía acabar cargando otra entrada distinta en el editor (la última añadida), perdiendo la imagen insertada; ahora se conserva la entrada abierta.

## [0.1.14] - 2026-12-05

### Añadido

- **Pruebas automáticas de la interfaz** sobre la ventana real, en un proceso aislado (sin red, con servidor X, bus D-Bus y HOME temporales) y en un job propio de la CI. Cierra #22.

### Corregido

- **Un cambio solo de formato** (negrita, cita, enlace, color…) ya se guarda en la caché local: antes se perdía al cerrar sin haber escrito nada.

## [0.1.13] - 2026-11-17

### Corregido

- **Las tildes ya no quedan flotando en los campos de texto** (IBus 1.5.29 + GTK4 no confirmaba la tecla muerta): si la sesión usa `GTK_IM_MODULE=ibus`, la aplicación usa el método de entrada integrado de GTK. Contrapartida: dentro de Bloguero no funcionan los motores de IBus que componen caracteres (japonés, chino, coreano…). Cierra #20.

### Cambiado

- **Documentos en doble idioma:** `CONTRIBUTING`, `PRIVACY`, `README`, `SECURITY` y `SUPPORT` pasan a ser un único fichero con español e inglés (como `CODE_OF_CONDUCT.md`) y desaparecen sus versiones `.en.md`. En el README, el logotipo y los badges van una sola vez.

## [0.1.12] - 2026-11-06

### Añadido
- **Registro de errores** en `~/.cache/bloguero/bloguero.log` (rotado, 200 KB): lo que antes se atrapaba en silencio y se mostraba solo como «Sin conexión» ahora deja la excepción y su traza, para poder diagnosticar fallos de sincronización.

### Corregido
- **La sincronización fallaba en cuanto el blog tenía más de 10 entradas** (la segunda página de resultados): la librería de Google rechazaba pedirla con varios estados a la vez («repeated value: status»), Bloguero se quedaba en «Sin conexión» y mostraba solo la caché, de modo que los borradores nuevos no aparecían y los cambios hechos en la web tampoco. Ahora las páginas se piden a mano con el `nextPageToken`.
- Los borradores borrados en la web ya se quitan también de la caché local al sincronizar (antes se quedaban para siempre y reaparecían al abrir sin conexión). Los que tienen cambios locales sin guardar se conservan.

## [0.1.11] - 2026-10-05

### Cambiado
- «Programar publicación» vuelve a ser una casilla (`Gtk.CheckButton`) en lugar de un interruptor (`Gtk.Switch`)

## [0.1.10] - 2026-10-05

### Cambiado
- El identificador de la aplicación (`Gtk.Application`) pasa de `dev.seguidodoblado.Bloguero`, que suponía un dominio propio, a `io.github.seguidodoblado.Bloguero`, la forma que exige Flathub para proyectos alojados en GitHub; no cambia ningún dato guardado

## [0.1.9] - 2026-10-05

### Added

- Política de privacidad (`PRIVACY.md` y `PRIVACY.en.md`), enlazada desde los README

### Fixed

- Sin sesión guardada pero con datos en la caché, la aplicación solo mostraba esos datos sin ofrecer cómo iniciar sesión. El aviso «No has iniciado sesión» lleva ahora un botón «Conectar con Google»; si el intento falla por falta de red, el botón sigue disponible para reintentarlo

## [0.1.8] - 2026-10-04

### Changed

- El menú principal de la cabecera muestra iconos del sistema junto a «Preferencias» y «Acerca de Bloguero»
- Empaquetado conforme a Debian: la aplicación se instala en `/usr/share/bloguero` (antes en `/opt/bloguero`), con fichero `copyright`, `changelog.Debian.gz`, páginas de manual en inglés y español y `md5sums`; el `.deb` pasa lintian sin errores
- Se añade `ruff` al proyecto (línea de 100, Python 3.11) y `pytest` encuentra el código sin instalarlo; las capturas de excepciones amplias de la interfaz llevan su motivo

### Added

- Integración continua (`ci.yml`: ruff, pytest y `.deb` con lintian) y despliegue (`cd.yml`: al subir una etiqueta `vX.Y.Z` ejecuta el CI sobre ese commit y, solo si pasa, deja la release en borrador con el mismo `.deb` que construyó el CI)

## [0.1.7] - 2026-10-04

### Changed

- Ventana «Acerca de»: usa la licencia GPL-3.0 o posterior predefinida de GTK en lugar de un texto propio, la autoría incluye el correo electrónico (como enlace) y la etiqueta del enlace al proyecto es la dirección del repositorio

### Added

- Créditos de traducción (`translator-credits`) en el catálogo de inglés, que se muestran en la vista de créditos del «Acerca de»

## [0.1.6] - 2026-10-04

### Added

- Ventana «Acerca de» estándar de GNOME (versión, licencia, autoría y enlace al proyecto), accesible desde un nuevo menú hamburguesa en la cabecera que también agrupa "Preferencias"

## [0.1.5] - 2026-10-02

### Removed

- `ui/markdown_toolbar.py`: módulo sin usar por la app, mantenido solo como referencia reutilizable para otros proyectos; Telegraph Writer ya implementó su propio `build_markdown_toolbar()` con el mismo patrón, así que cumplió su propósito

## [0.1.4] - 2026-10-01

### Fixed

- Quita la clase `success` de "Guardar borrador": Mint-Y no la estiliza para botones (ni la define ninguna hoja de estilo del tema), así que no tenía ningún efecto visual; el botón se queda neutro. "Publicar"/"Programar" sigue en verde (`suggested-action`, el color de acción principal en Mint-Y) y "Borrar" en rojo

## [0.1.3] - 2026-10-01

### Changed

- Botones del editor con color según su peso: "Guardar borrador" en verde (`success`), "Publicar"/"Programar" en azul (`suggested-action`); "Nueva entrada" y "Volver a borrador" se quedan neutros, "Borrar" sigue en rojo

## [0.1.2] - 2026-10-01

### Fixed

- El panel izquierdo (lista de entradas) crecía a la mitad de la ventana al maximizarla, en vez de quedarse en su ancho mínimo; ahora el `Gtk.Paned` deja todo el espacio extra al editor

## [0.1.1] - 2026-10-01

### Fixed

- El botón "Aplicar y reiniciar" de Preferencias no volvía a mostrar ventana en el `.deb` instalado: `sys.executable` quedaba apuntando al propio lanzador (`exec -a bloguero python3 ...` renombra `argv[0]`), así que el relanzamiento ejecutaba `/usr/bin/bloguero -m bloguero.app`, que esa app no reconocía como opción propia y se cerraba sola. Ahora se relanza desde `/proc/self/exe`, inmune a ese renombrado, lanzando un proceso nuevo de verdad y cerrando el actual con `quit()`
- El interruptor de "Programar publicación" (antes una casilla `Gtk.CheckButton`) apenas se distinguía en tema oscuro (Mint-Y-Dark): se sustituye por un `Gtk.Switch`, con indicador de color siempre visible

## [0.1.0] - 2026-10-01

### Added

- Estructura inicial del proyecto: paquete `bloguero` (auth, api, models, store, convert, ui) y tests básicos
- Empaquetado `.deb` (`build-deb.sh`, `debian/`) e icono de la app
- Selector de blog y filtros de estado (Publicadas/Borradores/Programadas)
- Botón "Volver a borrador" para despublicar una entrada
- Carga instantánea desde caché al arrancar, aviso de "sin conexión" y manejo de errores de red sin crashear
- Marca `dirty` real: los cambios sin guardar se persisten localmente al instante y no se sobrescriben al refrescar en segundo plano
- Detección de conflictos: si una entrada cambió en Blogger desde otro sitio mientras la editabas, se avisa antes de guardar y se puede elegir qué versión conservar
- Programar la publicación: casilla + selector de fecha/hora en el editor; "Publicar" pasa a "Programar" y usa `publishDate` de la API
- Editor enriquecido (WYSIWYG) nativo en GTK (negrita, cursiva, subrayado, tachado, título H1/H2, listas, cita, código, enlace, color de texto), en `ui/rich_text.py` — serializa directamente a/desde el HTML que espera la API de Blogger, sin Markdown de por medio; reutilizable en otros proyectos (solo depende de `Gtk.TextView`)
- Traducción al inglés (i18n real con `gettext`): toda la interfaz pasa por `_()`, catálogo `po/en.po`, scripts `i18n-extract.sh`/`i18n-compile.sh` y compilación automática al empaquetar
- Preferencias de idioma y tema (botón de engranaje en la cabecera): selector Sistema/Español/English y Sistema/Claro/Oscuro, persistidos en `~/.config/bloguero/settings.json` y aplicados reiniciando la app (el tema deriva la variante clara/oscura del tema GTK activo preservando el acento, como en Telegraph Writer)
