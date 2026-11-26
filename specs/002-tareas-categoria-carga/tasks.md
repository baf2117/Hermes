# Tareas — Spec 002: Agregar tareas desde su categoría e indicador de carga

Parte de `plan.md` (aprobado) y de `spec.md` (Estado: aprobada).

## Reglas comunes
- **Comando de tests** (de `CLAUDE.md`, desde la raíz y sin `cd`):
  `~/.hermes/venv/Scripts/python.exe -m unittest discover -s tests`, también con
  `-W error::SyntaxWarning`. RNF-7 (todo en verde) aplica a todas las tareas.
- **Lógica:** tests primero (en rojo), después el código y el comando de tests en verde.
- **Verificación de interfaz [P2]:** con la demo de datos ficticios `tests/browser/demo_server.py`
  en el puerto 47823 (47825 si hace falta un segundo servidor), sin parar el Hermes real, con el
  MCP de Playwright (consola y peticiones fallidas sin errores) y `tests/browser/medir.js`. Al
  terminar, parar los procesos de la demo y borrar sus carpetas temporales (`MEMORY.md`).
- **Checkpoint visual:** capturas en `specs/002-tareas-categoria-carga/checkpoint/Tn-<ancho>-<claro|oscuro>.png`
  (no se versionan); sin el sí del usuario no empieza la siguiente tarea de interfaz.
- **Sin archivos nuevos, sin dependencias nuevas y sin cambios en el formato de los datos
  guardados** (plan, apartado 9). Ninguna tarea toca el Python de `status.py` (rutas, Host,
  Origin, token, sesiones): solo la cadena `PAGE`.
- **Textos visibles:** solo los de la tabla 5.7 del plan, en `TEXTOS_SPEC_002`
  (`tests/test_page_texts.py`); cada tarea añade los que introduce.

## Lote A — Servidor y demo

- [x] **T1. Ámbito de tareas nuevas en `store.py`: regla pura `scoped_category`, gestor `Store.new_tasks(category=None)` con `ContextVar` y gancho en `add_task` que recoge los números creados e impone la categoría a las tareas nuevas y a los pasos de esas tareas nuevas (tests primero).** RF-6, RF-11, RF-15, RF-33
 - Depende de: ninguna
 - Toca: hermes/store.py, tests/test_taskedit.py
 - Paralelo: sí
 - Hecho cuando: los tests nuevos de `tests/test_taskedit.py` se han visto en rojo y pasan: `scoped_category` sin ámbito, tarea nueva, paso de tarea nueva y paso de tarea existente (plan 7.1); `new_tasks` devuelve los números de las tareas creadas dentro del ámbito y nada fuera de él; dos hilos a la vez (con eventos que fuerzan el cruce), uno con ámbito «casa» y otro sin él, dejan cada tarea en la suya; el esquema de la base no cambia; el comando de tests está en verde.

- [x] **T2. `TaskEditor._say` acepta `category` opcional: valida contra las categorías configuradas (error exacto de RF-32 sin llamar al modelo), ejecuta la orden dentro de `store.new_tasks(...)` y devuelve `created` (tests primero).** RF-5, RF-6, RF-11, RF-32, RF-33, RF-35, RNF-1, RNF-2, RNF-5
 - Depende de: T1
 - Toca: hermes/taskedit.py, tests/test_taskedit.py
 - Paralelo: no
 - Hecho cuando: los tests de la tabla 7.1 del plan, con un modelo simulado sin red, se han visto en rojo y pasan: tarea y pasos en «casa» aunque el modelo proponga «trabajo»; texto que nombra otra categoría; seguimiento «espero que…» y modelo caído también en «casa»; pasos a una tarea existente de «finanzas», completar o editar, dato para recordar y pregunta sin cambiar ninguna categoría y con `created` vacío; crear y hacer otra cosa en el mismo envío; categoría no configurada o vacía devuelve «La categoría <categoría> ya no existe; usa la caja de arriba.» sin crear tareas ni llamar al modelo; respuesta a «¿Para cuándo la dejo?» desde la caja de arriba con la categoría del modelo y «mejor ponla en trabajo» que la cambia; la caja de arriba (sin `category`) responde como hoy y devuelve `created`; por HTTP con Origin y token, `say` con `category` da 200 y la tarea en esa categoría, y sin token da 403 como hoy; el comando de tests está en verde.

- [x] **T3. Opción `--simular` de la demo: modelo ficticio sin red («lento» tarda 25 s, «falla» da error, «pregunta» contesta conversando, cualquier otro texto crea una tarea en «trabajo»); sin la opción, la demo se comporta como hoy.** RNF-6
 - Depende de: T2
 - Toca: tests/browser/demo_server.py
 - Paralelo: no
 - Hecho cuando: `tests/browser/demo_server.py --simular` arranca en 47823 con datos ficticios y, por la acción `say` de `/tasks`, cada texto de prueba da el comportamiento descrito (con `category` «casa», el texto normal deja la tarea en «casa»; sin ella, en «trabajo»); sin `--simular` la demo arranca y responde como antes; `--parar-con` sigue funcionando para cortar la conexión durante un envío «lento»; el comando de tests está en verde; los procesos de la demo quedan parados.

## Lote B — Página

- [x] **T4. Cabecera de tarjeta reestructurada (`div.group-head` con el botón de minimizar y el botón «+» como hermanos), con su CSS y el componente «+» en `docs/design.md`; «+» solo en categorías configuradas y fuera de «Terminadas».** RF-1, RF-2, RF-3, RF-9, RF-21, RF-22, RF-23, RF-24, RF-25, RF-36, RNF-3, RNF-4
 - Depende de: ninguna
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Checkpoint: visual
 - Hecho cuando: el comando de tests está en verde (con «Agregar tarea en <categoría>» en `TEXTOS_SPEC_002` y `tests/test_design_tokens.py` sin cambios); verificación [P2] con la demo: el «+» sale en tarjetas desplegadas y minimizadas de categorías configuradas, no en «Terminadas» ni en categorías no configuradas ni hay tarjeta para categorías sin tareas; Tab lo alcanza en el orden visual, Enter y Espacio lo activan sin minimizar ni desplegar, y la cabecera fuera del «+» minimiza como hoy; `aria-label`, `aria-expanded` y `data-focus="add:<categoría>"` presentes; zona de 44×44 px a 375 px y de 32 px de alto con ratón por encima de 640 px; nombre largo partido sin tapar el «+»; `medir.js` sin desbordes ni contrastes por debajo de 3:1 en el icono; no aparece ningún interruptor nuevo en Ajustes → Funciones; capturas del checkpoint a 375×812 y 1280×800 en claro y en oscuro aprobadas por el usuario.

- [x] **T5. Campo de categoría (`.group-say`): abrir con el «+» (también con la tarjeta minimizada), uno solo a la vez, «Enviar» `.ghost` y «Cerrar» con ✕, cierre con Escape, «Cerrar» y «+», conservación en los refrescos y `reconciliar()` al perder la tarjeta o su «+» o al cambiar de vista; todavía sin enviar.** RF-4, RF-8, RF-10, RF-21, RF-22, RF-23, RF-26, RF-27, RF-28, RF-30, RF-36, RNF-3
 - Depende de: T4
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde (con «Nueva tarea en <categoría>…», «Nueva tarea en <categoría>», «Enviar a <categoría>» y «Cerrar» en `TEXTOS_SPEC_002`, y el componente en `docs/design.md`); verificación [P2] con la demo: el «+» abre el campo con el foco dentro y la lista de una tarjeta minimizada sigue oculta; `maxlength=500`; Escape, «Cerrar» y el mismo «+» cierran, descartan y devuelven el foco al «+»; el «+» de otra tarjeta cierra el anterior y abre el nuevo; un refresco automático mantiene el campo, su texto, el foco y la selección; filtrar, pasar a «Terminadas», cambiar a Calendario o a otra vista cierran el campo y, si el foco estaba dentro, lo llevan a la caja de arriba; a 375 px el campo y sus botones caben sin desplazamiento horizontal y con zonas de 44×44 px.

- [x] **T6. Máquina de envíos (`sends`, `submit`, `terminar`, `pintar` con el bloqueo, `panelText` con el prefijo «En <categoría>: »): la caja de arriba y el campo de categoría envían por `say` (con `category` desde la tarjeta) y el éxito vacía la caja o cierra el campo con el foco según RF-17.** RF-4, RF-5, RF-7, RF-15, RF-17, RF-19, RF-29, RF-34, RF-35, RNF-2, RNF-3
 - Depende de: T5, T2, T3
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde (con «En <categoría>: » en `TEXTOS_SPEC_002`); verificación [P2] con la demo `--simular`: Enter o «Enviar» con texto envía y la tarea queda en la categoría de la tarjeta; vacío o con espacios no envía; durante el envío el campo es de solo lectura y «Enviar», «Cerrar», Escape y su «+» no hacen nada, sin segundo envío; reabrir el «+» de una categoría con su envío en curso muestra el texto enviado bloqueado; la caja de arriba y una tarjeta envían a la vez; el resto de la página se puede usar; al terminar bien la caja se vacía o el campo se cierra, el foco va al «+» (o a la caja de arriba si ya no está) solo si estaba dentro, y el panel se abre con «En <categoría>: » y la respuesta; una pregunta de Hermes desde la tarjeta cierra el campo; el botón de hablar sigue como hoy; la petición lleva Origin y `X-Hermes-Token` como la caja de arriba.

- [x] **T7. Indicador de carga: barra `#loadbar` fija en el borde superior (verdín, tramo del 40 % en bucle de 1,6 s y solo opacidad con reducir movimiento), texto de espera `#say-wait` y `.wait` con el cambio a «Sigue pensando…» a los 20 s, región `#say-status` y `aria-busy`; excepciones E8 y E9 y los componentes en `docs/design.md`.** RF-12, RF-13, RF-14, RF-16, RF-19, RF-20, RF-21, RF-22, RNF-3, RNF-4
 - Depende de: T6
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde, con «Hermes está pensando…» y «Sigue pensando…» en `TEXTOS_SPEC_002` y `tests/test_design_tokens.py` aceptando E8 (`#loadbar`, animación en bucle de más de 300 ms con curva lineal) y E9 (`#loadbar i`, `background` en verdín contra el principio 1); verificación [P2] con la demo `--simular` y un texto «lento»: la barra se ve en Tareas y en otras vistas mientras quede algún envío y se va al terminar el último; «Hermes está pensando…» junto al campo de origen que se muestra y «Sigue pensando…» a los 20 s, cada envío con su contador; `#say-status` anuncia el inicio y «Sigue pensando…» solo con el campo a la vista; `aria-busy` en el formulario de origen y en la barra; con `browser_emulate_media` de reducir movimiento la barra no se desplaza; claro y oscuro con `medir.js` sin contrastes por debajo de 3:1 en la barra ni de 4,5:1 en el texto de espera.

- [x] **T8. Fallos de un envío: texto editable en su campo abierto, `keep` para el campo cerrado y su devolución al reabrir el «+», error de RF-32 sin prefijo y con «Texto enviado: «<texto>»», conexión cortada, y sin conservar nada con 401/403 (D-6).** RF-18, RF-31, RF-32, RF-34, RNF-3
 - Depende de: T7
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde (con «Texto enviado:» y «La categoría <categoría> ya no existe; usa la caja de arriba.» y «Esa categoría ya no existe; usa la caja de arriba.» en `TEXTOS_SPEC_002`); verificación [P2] con la demo `--simular`: «falla» con el campo abierto deja el texto editable y el error en el panel con su estilo, con «En <categoría>: » delante; con el campo cerrado (por otro «+» o por cambiar de vista) no se reabre, sale el error y el texto vuelve al reabrir el «+» de esa categoría; si al fallar la tarjeta no tiene «+» («Terminadas»), el panel añade «Texto enviado: «<texto>»» en la línea siguiente; una categoría borrada en Ajustes con el campo abierto da el error sin prefijo y con el texto enviado; cortar la demo con `--parar-con` durante un «lento» da «No pude comunicarme con Hermes. Revisa tu conexión.»; con 401/403 la página va al acceso o recarga como hoy y no se guarda nada.

- [x] **T9. Línea «No se ve con el filtro actual.»: extraer `stateMatcher(data)` de `renderTasks` sin cambiar su comportamiento y añadir `hiddenByFilter` con el filtro que hay al llegar la respuesta, solo en la Lista de Tareas.** RF-33, RF-34, RNF-3
 - Depende de: T8
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde (con «No se ve con el filtro actual.» en `TEXTOS_SPEC_002`); la lista con cada filtro de estado y chip muestra las mismas tareas que antes del cambio; verificación [P2] con la demo `--simular`: desde la caja de arriba con el chip «casa» (la demo crea en «trabajo») y desde una tarjeta con el filtro «Urgentes» sale la línea una sola vez, tras la respuesta (y tras «En <categoría>: »); no sale si la tarea nueva o uno de sus pasos pendientes cumple el filtro, ni si la categoría solo está minimizada, ni si la respuesta llega en Calendario u otra vista; cambiar el filtro durante un «lento» decide con el filtro del final.

## Lote C — Verificación

- [ ] **T10. Verificación completa de la interfaz (RNF-6) con la demo `--simular` a 375×812, 1280×800 y 800×900, en claro, en oscuro y con reducir movimiento, y corrección de lo que salga.** RF-1 a RF-5, RF-7 a RF-10, RF-12 a RF-23, RF-25 a RF-36, RNF-4, RNF-6
 - Depende de: T9, T3
 - Toca: hermes/status.py (compartido) (solo correcciones que salgan de la verificación), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: la lista de comprobaciones de 7.2 del plan pasa entera en los tres anchos y en los tres modos, con la consola y las peticiones fallidas sin errores y `medir.js` sin desbordes, sin zonas pulsables por debajo de RF-23 y sin contrastes por debajo de RF-21; si hubo correcciones, el comando de tests sigue en verde; los procesos de la demo quedan parados y sus carpetas borradas.

- [ ] **T11. Comprobación final en la copia real de Hermes (http://127.0.0.1:47822) con datos temporales y reinicio.** RF-6, RF-24, RNF-2, RNF-7
 - Depende de: T10
 - Toca: ninguna ruta del repositorio (solo datos temporales de la copia real, que se borran)
 - Paralelo: no
 - Hecho cuando: el comando de tests (también con `-W error::SyntaxWarning`) está en verde; Hermes se reinicia con `schtasks /End /TN "Hermes"`, esperando a que 47822 quede libre, y `schtasks /Run /TN "Hermes"`; en 47822 se crea una tarea ficticia desde el «+» de una categoría, se comprueba que queda en esa categoría, se ve la barra mientras se procesa y se borra; no queda ningún dato temporal; se informa solo de cantidades, nunca del contenido de datos reales.

## Cobertura RF → tareas

| RF / RNF | Tareas |
|---|---|
| RF-1, RF-2, RF-3, RF-25 | T4, T10 |
| RF-4 | T5, T6, T10 |
| RF-5 | T2, T6, T10 |
| RF-6 | T1, T2, T11 |
| RF-7 | T6, T10 |
| RF-8, RF-10, RF-26, RF-27, RF-28, RF-30 | T5, T10 |
| RF-9 | T4, T10 |
| RF-11 | T1, T2 |
| RF-12, RF-13, RF-14, RF-16, RF-20 | T7, T10 |
| RF-15 | T1, T6, T10 |
| RF-17, RF-29, RF-35 | T6, T10 (RF-35 también T2) |
| RF-18, RF-31 | T8, T10 |
| RF-19 | T6, T7, T10 |
| RF-21, RF-22, RF-23 | T4, T5, T7, T10 |
| RF-24 | T4, T11 |
| RF-32 | T2, T8, T10 |
| RF-33 | T1, T2, T9, T10 |
| RF-34 | T6, T8, T9, T10 |
| RF-36 | T4, T5, T10 |
| RNF-1 | T2 |
| RNF-2 | T2, T6, T11 |
| RNF-3 | T4 a T9 |
| RNF-4 | T4, T7, T10 |
| RNF-5 | T1, T2 |
| RNF-6 | T3, T10 |
| RNF-7 | todas (T11 al cierre) |
