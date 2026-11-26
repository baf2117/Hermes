# Plan — Spec 002: Agregar tareas desde su categoría e indicador de carga

Parte de `spec.md` (Estado: aprobada) y de `clarify.md` (C-01 a C-33, todas resueltas).
Plan aprobado por el usuario, con D-1, D-7 y D-8 cerradas, igual que la interpretación de
«recordatorio» (RNF-5), los textos nuevos (RNF-3) y la lista de archivos que se modifican.

## 1. Resumen del enfoque

- **Servidor (mínimo):** la acción `say` que ya existe en `/tasks` acepta un campo opcional
  `category` (D-1). `TaskEditor._say` valida la categoría (RF-32) y ejecuta la orden dentro de un
  **ámbito de tareas nuevas** de `store.py`: toda tarea que se cree en esa llamada, venga de donde
  venga (modelo, seguimiento, apunte o el guardado de emergencia si el modelo falla), se guarda ya en
  la categoría de la tarjeta, igual que sus pasos; lo que no es una tarea nueva no se toca (D-2). La
  respuesta añade `created` (los números de las tareas nuevas) para que la página decida RF-33.
- **Página (`status.py`, solo la cadena `PAGE`):** el «+» en la cabecera de cada tarjeta, el campo de
  categoría, la barra de carga y el texto de espera, y una única máquina de estados de los envíos en
  el script. No se toca nada de Python en `status.py`: ni rutas, ni Host, ni Origin, ni token, ni
  sesiones.
- **Sin archivos nuevos, sin dependencias nuevas y sin cambios en el formato de los datos guardados**
  (ver apartado 9).

## 2. Archivos y responsabilidades

| Archivo | Qué cambia | RF |
|---|---|---|
| `hermes/store.py` | Ámbito de tareas nuevas: `Store.new_tasks(category=None)` (gestor de contexto con una `ContextVar`, aislado por hilo) que recoge los números de las tareas que crea `add_task` y, si trae categoría, la impone a las tareas nuevas y a los pasos de esas tareas nuevas. Regla pura `scoped_category(...)`. Sin cambios en el esquema. | RF-6, RF-11, RF-33 |
| `hermes/taskedit.py` | `_say` acepta `category` opcional: valida (error exacto de RF-32 sin llamar al modelo), envuelve `assistant.handle_text` en `store.new_tasks(...)` (con o sin categoría) y devuelve `{"ok", "message", "created"}`. | RF-5, RF-6, RF-11, RF-32, RF-33, RF-35, RNF-1, RNF-2 |
| `hermes/status.py` (compartido) | Solo `PAGE`: HTML de la barra (`#loadbar`), del texto de espera de la caja de arriba (`#say-wait`) y de la región de anuncios (`#say-status`, `.sr-only`); CSS de cabecera de tarjeta, «+», campo de categoría, barra y texto de espera; script: máquina de envíos, campo de categoría, cabecera reestructurada, conservación en refrescos, línea de filtro y panel de respuesta. | RF-1 a RF-5, RF-7 a RF-10, RF-12 a RF-36 |
| `docs/design.md` | Componentes nuevos (botón «+», campo de categoría, barra de carga, texto de espera) y dos excepciones: E8 (animación en bucle de la barra) y E9 (verdín en la barra de progreso, D-7). | RF-20, RF-21, RF-23 |
| `tests/test_taskedit.py` | Tests de RNF-5 (reglas de la categoría), de `scoped_category`, del aislamiento entre hilos y del endpoint (RNF-2). | RNF-5, RNF-2, RNF-7 |
| `tests/test_page_texts.py` | Conjunto cerrado `TEXTOS_SPEC_002` con los textos visibles nuevos que permite RNF-3 (el test actual rechaza cualquier texto visible nuevo fuera de `ACCESIBLES`). | RNF-3 |
| `tests/browser/demo_server.py` | Opción `--simular`: un modelo ficticio sin red (respuesta lenta, error, crear tarea en otra categoría, pregunta) para la verificación de RNF-6. Sin ella, la demo se comporta como hoy. | RNF-6 |

No cambian: `hermes/__main__.py` (la acción `tasks` ya está conectada a `TaskEditor`),
`hermes/assistant.py`, `hermes/extras.py`, `tests/test_design_tokens.py` (lee las excepciones de
`docs/design.md`), `.gitignore` (no hay tecnología nueva; las capturas del checkpoint ya se ignoran).

## 3. Lógica pura separada de la E/S

| Pieza | Dónde | Pura / E/S |
|---|---|---|
| `scoped_category(scope_category, parent_id, new_ids, proposed) -> str` | `store.py` | Pura: decide la categoría de una fila nueva. |
| `Store.new_tasks(...)` y el gancho en `add_task` | `store.py` | E/S (SQLite), aplica la regla pura. |
| Validación de `category` y mensaje de RF-32 | `taskedit.py` | Pura (lee `config.categories`). |
| `hiddenByFilter(data, createdIds, state, chip)` | script de `PAGE` | Pura: regla de «Cumplir el filtro», con el mismo emparejador que la lista. |
| `panelText(origin, body, extra)` | script de `PAGE` | Pura: compone prefijo, cuerpo y líneas extra en el orden de RF-34. |
| `submit()`, `send()`, `loadTasks()`, temporizadores | script de `PAGE` | E/S (HTTP y DOM). |

Para no duplicar la regla del filtro (RF-33 «con la misma regla que usa hoy la lista»), el
emparejador de estados de `renderTasks` (`MATCH` y «ella o uno de sus pasos pendientes») se extrae a
una función `stateMatcher(data)` que usan tanto `renderTasks` como `hiddenByFilter`. Es un
movimiento de código sin cambio de comportamiento.

## 4. Algoritmo (pseudocódigo)

### 4.1 Servidor

```text
# store.py
scoped_category(scope_cat, parent_id, new_ids, proposed):
    si scope_cat es None: devolver proposed
    si parent_id es None o parent_id ∈ new_ids: devolver scope_cat     # tarea nueva o paso de una tarea nueva
    devolver proposed                                                 # paso de una tarea que ya existía (RF-11)

Store.new_tasks(category=None):           # gestor de contexto
    scope = {category, ids: []}; token = _NEW_TASKS.set(scope)
    ceder scope.ids; al salir: _NEW_TASKS.reset(token)

Store.add_task(..., category, parent_id, ...):
    scope = _NEW_TASKS.get()
    si scope: category = scoped_category(scope.category, parent_id, scope.ids, category)
    INSERT como hoy; si scope: scope.ids.append(id nuevo)

# taskedit.py
_say(payload):
    text = validar como hoy (vacío → «Escribe una tarea o una orden.»)
    raw = payload.get("category")                         # ausente = caja de arriba
    si raw no es None:
        forced = assistant._clean_category(raw)
        si forced es None: EditError(f"La categoría {nombre} ya no existe; usa la caja de arriba.")   # RF-32, sin llamar al modelo
        (categoría vacía o nula: EditError("Esa categoría ya no existe; usa la caja de arriba.") — añadida durante T2, aprobada por el usuario)
    con store.new_tasks(forced o None) como created:
        message = assistant.handle_text(texto normalizado[:500]).text   # orden normal (RF-5, RF-11)
    devolver {"message": message, "created": created}
```

El ámbito vive solo durante esa llamada y en ese hilo (`ThreadingHTTPServer` atiende cada petición
en su hilo), así que un envío de la caja de arriba simultáneo no hereda la categoría, y la respuesta
a una pregunta de Hermes (RF-35), que llega en otro envío sin categoría, tampoco. Una corrección
posterior («mejor ponla en trabajo») va por `update_task`, fuera de `add_task`, y cambia la
categoría como hoy (RF-6).

### 4.2 Página

Estado del script:

```text
sends = Map(clave → {cat | null, text, slow, timer})   # clave "say" o "cat:<categoría>"; uno por campo de origen (RF-15)
keep  = Map(categoría → texto)                           # texto de un envío fallido con su campo cerrado (RF-31)
comp  = null | {cat, form, input, sendBtn, closeBtn, wait}   # el único campo de categoría abierto (RF-27)
```

Envío (caja de arriba con `cat = null`, o un campo de categoría):

```text
submit(cat, raw):
    text = raw.trim(); si vacío → nada (RF-7)
    si sends.has(clave(cat)) → nada (RF-15, RF-29)
    s = {cat, text, slow: false}; sends.set(clave, s)
    s.timer = a los 20 s: s.slow = true; pintar(); si se muestra su campo de origen → anunciar «Sigue pensando…» (RF-14, RF-16)
    pintar(); anunciar «Hermes está pensando…» (RF-12, RF-13, RF-16)
    intentar:
        data = send("/tasks", {action: "say", text, category?: cat})
        estado = stateFilter, chip = filter, enLista = vista Tareas y modo Lista      # el filtro al llegar la respuesta (RF-33)
        terminar(s)
        si cat es null: vaciar la caja de arriba (sigue abierta)                      # RF-17
        si no, si comp.cat == cat: focoDentro = comp contiene el foco; cerrar comp    # RF-17, RF-35
        await loadTasks(true)                                                         # actualiza la vista (RF-17)
        extra = enLista y hiddenByFilter(lastTasks, data.created, estado, chip) ? «No se ve con el filtro actual.» : —
        talkShow("", panelText(cat, data.message, extra))                             # RF-33, RF-34
        si focoDentro: foco al «+» de cat (data-focus="add:cat") o, si ya no está, a la caja de arriba
    si falla (e):
        terminar(s)
        si e es de sesión caducada o reinicio (401/403): nada más (la página ya va al acceso o recarga) (RF-18)
        err = conexión cortada ? «No pude comunicarme con Hermes. Revisa tu conexión.» : e.message
        borrada = cat y err == «La categoría <cat> ya no existe; usa la caja de arriba.»
        abierto = cat es null o comp.cat == cat
        si abierto: dejar el texto en su campo, ya editable (RF-18)
        si no: keep.set(cat, text) (RF-31)
        mostrarTexto = borrada o (cat y no abierto y no tieneMas(cat))           # tieneMas al momento del fallo
        talkShow("", panelText(borrada ? null : cat, err, mostrarTexto ? «Texto enviado: «text»» : —), error)   # RF-31, RF-32, RF-34

terminar(s): clearTimeout(s.timer); sends.delete(clave); pintar()
pintar(): barra visible si sends no está vacío (aria-busy); para cada campo de origen que se muestra:
          aria-busy en su formulario, campo de solo lectura, «Enviar» desactivado (y «Cerrar» en el de categoría),
          texto de espera «Hermes está pensando…» o «Sigue pensando…» (RF-12, RF-13, RF-16, RF-29)
panelText(cat, cuerpo, extra): (cat ? "En " + cat + ": " : "") + cuerpo + (extra ? "\n" + extra : "")
tieneMas(cat): vista Tareas, modo Lista, estado ≠ «Terminadas», cat ∈ categorías configuradas y su tarjeta se muestra
```

Campo de categoría:

```text
«+» de cat:
    si comp.cat == cat: si sends.has(cat) → nada (RF-29); si no → cerrar comp y foco al «+» (RF-28)
    si comp abierto de otra cat: cerrarlo (lo escrito se descarta; su envío sigue) (RF-27)
    comp = crear campo para cat, debajo de la cabecera, también con la tarjeta minimizada (RF-4)
    si sends.has(cat): poner su texto enviado, bloqueado, con su texto de espera (RF-4, RF-29)
    si no, si keep.has(cat): poner ese texto, editable, y quitarlo de keep (RF-31)
    foco al campo
Escape o «Cerrar»: si sends.has(cat) → nada (RF-29); si no → cerrar, descartar y foco al «+» (RF-8)
Enter o «Enviar»: submit(cat, campo) (RF-5); maxlength 500

renderTasks(data):
    antes de vaciar #groups: focoDentro = comp contiene el foco; guardar selección
    cada tarjeta: <div class="group-head"> con el botón de minimizar (como hoy) y, si se puede agregar, el «+» al lado (RF-1, RF-3, RF-25)
    si comp.cat es esta tarjeta y tiene «+»: volver a colocar el MISMO nodo comp.form tras la cabecera (RF-10)
    al final (también en la rama Calendario): reconciliar()
reconciliar(): si comp no quedó en la página → cerrar comp y descartar lo no enviado; si focoDentro → foco a la caja de arriba (RF-30)
               si quedó y focoDentro → devolver foco y selección al campo (RF-10)
showView(): si la vista no es Tareas → reconciliar() (RF-30)
```

## 5. Interfaz

Diseño decidido con la skill `sdd-design`, sobre `docs/design.md` (aprobado) y las referencias de
`docs/references/` (Linear y Raycast), tomadas como principio y no como copia. **Este apartado es el
plan de diseño que se presenta al usuario antes de construir.**

### 5.1 Contexto y principios
- **Modo:** Operar (el de todo Hermes). Precisión y estados claros; movimiento solo donde comunica un
  estado que dura (la espera).
- **Paleta, tipografía, espaciado, radios:** los tokens de `docs/design.md`, sin tokens nuevos.
- **Un solo acento** (decisión del usuario): el verdín sigue marcando la acción principal (el
  «Enviar» de la caja de arriba), la selección y el foco. El «Enviar» del campo de categoría es
  **secundario** (`.ghost`), para que la tarjeta no compita con la acción principal de la vista. La
  barra va en verdín (D-7, excepción E9).
- **El estado vive en el texto y en la forma:** la espera se dice con palabras («Hermes está
  pensando…»), no solo con la barra; el campo bloqueado se reconoce por «Enviar» y «Cerrar»
  desactivados, no por un color.
- **De Linear** (principio): la cabecera de grupo con su contador y una acción compacta al final, sin
  sombra; transiciones de color de 100-160 ms. **De Raycast** (principio): jerarquía por luminosidad
  (el «+» en `--ink-2`, nunca en acento) y anillo de foco de 2 px. Se descarta de ambas lo que ya
  descarta `docs/design.md` (acento fuera de los controles, cuerpos de 12-15 px, objetivos de 32 px en
  el teléfono).

### 5.2 Cabecera de tarjeta y botón «+»
- La cabecera pasa de ser un `<button>` a un `<div class="group-head">` con dos hermanos: el botón de
  minimizar/desplegar (punto, nombre, contador, chevron; mismo `aria-expanded` y misma etiqueta que
  hoy) y el «+» a su derecha. Ninguno dentro del otro (RF-3). El borde inferior de 1 px `--line`, como
  hoy.
- «+»: estilo `.icon-btn` (transparente, icono SVG de 16 px con trazo de 2 px en `currentColor` =
  `--ink-2`; encima `--surface-soft` + `--ink`; pulsado `scale(.97)`; foco con el anillo). Zona de
  44×44 px con puntero táctil o a ≤ 640 px, y de 32×32 px con ratón por encima (RF-23). Siempre
  visible, no depende del ratón (RF-36). `aria-label="Agregar tarea en <categoría>"`,
  `aria-expanded` según su campo, `data-focus="add:<categoría>"` (RF-2).
- Contraste: `--ink-2` sobre `--surface` 9,17 (claro) y 8,27 (oscuro), ≥ 3:1 (RF-21).
- Nombre largo: sigue partiéndose en líneas como hoy (`min-width:0`, `overflow-wrap:anywhere`)
  dentro del botón de minimizar; el «+» es `flex:none` y nunca queda debajo del texto (RF-22).
  Alternativa descartada: cortar a una línea con «…» (cambia lo que ya se ve hoy en todas las
  tarjetas, sin que la spec lo pida). Aprobada por el usuario.

### 5.3 Campo de categoría
- Formulario `.group-say` justo debajo de la cabecera, también con la tarjeta minimizada (la lista
  sigue oculta). Relleno `--sp-3` `--sp-4` (`--sp-3` a ≤ 640 px, como la cabecera); borde inferior
  `--line` si debajo hay tareas.
- Una fila: campo (`--surface-soft` por estar dentro de tarjeta, borde `--line-strong`, 16 px, alto
  44, `maxlength=500`, `enterkeyhint=send`), «Enviar» `.ghost` y «Cerrar» `.icon-btn` con ✕ en SVG.
  A 375 px el campo queda en ~180 px útiles; con zonas de 44 px a ≤ 640 px (RF-22, RF-23, RF-26).
- Debajo, el texto de espera cuando hay envío en curso (ver 5.5).
- Estados: reposo; foco (borde `--accent` + anillo); **en curso**: campo de solo lectura (el texto
  enviado se sigue leyendo, sin la opacidad de desactivado), «Enviar» y «Cerrar» desactivados
  (`--surface-soft` + `--ink-3` y `--ink-3`), `aria-busy="true"` en el formulario; **error**: el
  texto vuelve editable y el error sale en el panel de respuesta (no hay error en línea; RF-18).

### 5.4 Barra de carga
- `#loadbar` fuera de las vistas (se ve en cualquiera, RF-12), `role="progressbar"` sin valor
  (indeterminada), `aria-label="Hermes está pensando…"`, `aria-busy="true"`, `pointer-events:none`.
- Posición (D-8): fija en el borde superior de la ventana, bajo la zona segura y por encima de la
  cabecera, visible en todas las vistas. Alto 4 px (`--sp-1`), sin pista: un tramo del 40 % del ancho que recorre la barra de
  izquierda a derecha en bucle.
- **Movimiento:** solo `transform: translateX`, curva lineal (movimiento constante, `motion.md`),
  ciclo de 1,6 s, en bucle mientras quede algún envío. Aparece y desaparece sin transición. Supera
  los 300 ms y usa una curva que no es token: necesita la excepción **E8** en `docs/design.md`
  (como E3 y E4).
- **Reducir movimiento (RF-20):** sin desplazamiento: el tramo ocupa todo el ancho y solo cambia de
  opacidad (1 → 0,7, alterno, 1 s), igual que el icono de espera del botón de hablar. *Ajustado
  durante T7, aprobado por el usuario: el valle de 0,45 bajaba el contraste de 3:1.*
- Color (D-7): verdín `--accent`, con la excepción **E9** en `docs/design.md` contra el principio 1.
  Contraste sobre `--bg`: 5,80 (claro) y 9,03 (oscuro), ≥ 3:1 (RF-21).

### 5.5 Texto de espera y anuncios
- Caja de arriba: línea `#say-wait` justo debajo del formulario; campo de categoría: línea `.wait`
  debajo de su fila. 14 px (`--fs-sm`), 500, `--ink-2` (9,17 / 8,27 sobre `--surface`; 8,45 / 8,92
  sobre `--bg`), sin icono ni animación. Textos: «Hermes está pensando…» y, a los 20 s, «Sigue
  pensando…» (RF-13, RF-14). Ocupa su línea solo mientras se muestra: el contenido de debajo baja una
  línea (unos 20 px) sin animación. Alternativa descartada: reservar la línea siempre (añade espacio
  vacío fijo a la vista más usada).
- Anuncios: una sola región `#say-status` (`.sr-only`, `role="status"`). Se anuncia el inicio
  siempre y «Sigue pensando…» solo si su campo de origen se muestra (RF-16). Los textos visibles de
  espera no son regiones vivas, para que al volver a colocar el campo en un refresco no se anuncien
  otra vez.
- Botón principal en curso: `docs/design.md` prevé «mismo texto + icono de espera». Se deja el botón
  desactivado y sin icono: la espera ya la dicen el texto y la barra, y un icono girando más sería
  otra animación en bucle sin aprobar. Aprobado por el usuario (alternativa descartada: el icono de
  espera que prevé `docs/design.md`).

### 5.6 Panel de respuesta
- El mismo `#talk-panel` y `talkShow()` de hoy: sustituye el contenido y se abre si estaba cerrado
  (RF-34). Su `.said` ya respeta los saltos de línea (`white-space:pre-line`), así que la línea
  «No se ve con el filtro actual.» y «Texto enviado: «…»» van en la línea siguiente. Error con el
  estilo de error de hoy (`--danger`).

### 5.7 Textos exactos (RNF-3, aprobados por el usuario)
| Dónde | Texto |
|---|---|
| Etiqueta del «+» | «Agregar tarea en <categoría>» |
| Marcador del campo | «Nueva tarea en <categoría>…» |
| Etiqueta accesible del campo | «Nueva tarea en <categoría>» |
| Botón Enviar del campo | visible «Enviar»; etiqueta «Enviar a <categoría>» (contiene el texto visible) |
| Botón Cerrar del campo | ✕ en SVG; etiqueta «Cerrar» |
| Texto de espera y anuncio | «Hermes está pensando…» · «Sigue pensando…» |
| Etiqueta de la barra | «Hermes está pensando…» |
| Panel | «En <categoría>: » · «No se ve con el filtro actual.» · «Texto enviado: «<texto>»» |
| Error de RF-32 (servidor) | «La categoría <categoría> ya no existe; usa la caja de arriba.» |
| Error de RF-32 con categoría vacía o nula (servidor; añadida durante T2, aprobada por el usuario) | «Esa categoría ya no existe; usa la caja de arriba.» |
| Conexión cortada | «No pude comunicarme con Hermes. Revisa tu conexión.» (ya existe en la página) |

`<categoría>` va tal como se guarda (en minúsculas), como en los ejemplos de la spec.

## 6. Decisiones

### D-1 · Cómo fijar la categoría en el servidor (aprobada por el usuario)
- **Elegida:** campo opcional `category` en la acción `say` que ya existe en `/tasks`. El envío
  pasa por la misma ruta, con el mismo Origin, el mismo token `X-Hermes-Token` y las mismas sesiones
  que la caja de arriba (RNF-2); no se añade ninguna ruta a la lista de rutas permitidas y no se toca
  ni una línea de Python de `status.py`. Sin `category`, `say` se comporta exactamente como hoy.
- **Descartada:** una acción nueva (`say_in`) en el mismo `TaskEditor`. También deja intacta la
  seguridad, pero duplica la validación y el camino de `say` para una diferencia de un campo.
- **Descartada:** una ruta nueva (`/tasks-category` con su `set_action`). Obliga a
  tocar la lista de rutas permitidas de `_post`, junto al código de seguridad que la spec deja fuera.
- **Descartada también:** anteponer «en casa:» al texto para el modelo. No es determinista y
  rompe RF-6 si el modelo propone otra cosa.

### D-2 · Cómo se impone la categoría a las tareas nuevas
- **Elegida:** ámbito de tareas nuevas en `store.py` (`ContextVar`, por hilo) consultado en
  `add_task`. Cubre todos los caminos que crean tareas desde un texto (`assistant._create` y sus
  pasos, el guardado de emergencia si el modelo falla, el seguimiento «espero que…» de `extras.py`) y
  los que se añadan mañana, sin tocarlos. Como la categoría se pone al insertar, la confirmación de
  Hermes («Listo, la anoté: … casa · …») ya muestra la categoría correcta.
- **Descartada:** corregir la categoría después de `handle_text`. La respuesta ya diría la categoría
  del modelo, contradiciendo lo guardado.
- **Descartada:** una variable de contexto en `Assistant` consultada en cada sitio que crea tareas.
  Son tres sitios en dos módulos y cualquier camino nuevo se olvidaría.
- **Descartada:** diferenciar por el número máximo de tarea antes y después. Con dos envíos a la vez
  (RF-15) se mezclarían las tareas de uno y otro.

### D-3 · Cómo sabe la página qué tareas son nuevas (RF-33)
- **Elegida:** la respuesta de `say` añade `created` (números de las tareas nuevas, del mismo
  ámbito). La página, tras refrescar, aplica la regla de la lista con el filtro capturado al llegar la
  respuesta. Es un campo más en la respuesta JSON, no en los datos guardados.
- **Descartada:** comparar la lista antes y después en la página. Otro dispositivo o un envío
  simultáneo pueden crear tareas en medio.

### D-4 · Cómo distingue la página el error de RF-32
- **Elegida:** compara el mensaje con el texto exacto que ella misma compone para esa categoría.
  `status.act` solo devuelve `error` y cambiarlo sería tocar `status.py` en Python.
- **Descartada:** un código de error nuevo en la respuesta (requiere cambiar `status.act`).

### D-5 · Conservar el campo en los refrescos (RF-10)
- **Elegida:** el campo es un único nodo que sobrevive a `renderTasks` y se vuelve a colocar en la
  tarjeta nueva, devolviendo foco y selección si los tenía. El texto no se copia, así que no se
  pierde lo que se escribe entre medias.
- **Descartada:** dejar de reconstruir la lista entera. Cambiaría a fondo `renderTasks` sin que la
  spec lo pida.

### D-6 · Sesión caducada o reinicio (RF-18)
- **Elegida:** `send()` marca el error de 401/403 (sin cambiar lo que hace hoy: ir a `/login` o
  recargar) y `submit()` no guarda ni muestra nada en ese caso.

### D-7 · Color de la barra (aprobada por el usuario)
El usuario pidió la barra en verdín; el principio 1 de `docs/design.md` prohíbe el acento en
barras de progreso. Por la jerarquía de `sdd-design`, la petición explícita del usuario pesa más que
`docs/design.md`, y el choque queda registrado como excepción.
- **Elegida: verdín `--accent` con la excepción E9 en `docs/design.md`** (`#loadbar i`,
  `background`, rompe el principio 1). Motivo: es la única señal de espera de toda la página y el
  usuario la pidió en verdín; el verdín sigue siendo el único color de acento («un solo acento»).
  Contraste `--accent` sobre `--bg`: 5,80 (claro) y 9,03 (oscuro).
- **Descartada: neutro `--ink-3`**, como las barras de Gastos y el medidor de En vivo. Cumplía el
  principio 1 sin excepción (contraste 5,00 y 6,16), pero no es lo que pidió el usuario.
- **Descartada: neutro `--ink-2`**. Cumplía el principio 1 (contraste 8,45 y 8,92), por el mismo
  motivo.

Numeración de las excepciones nuevas en `docs/design.md`: **E8** = animación en bucle de la barra
(más de 300 ms y curva lineal, necesaria con cualquier color) y **E9** = verdín en la barra de
progreso. Son dos excepciones separadas.

### D-8 · Posición de la barra (aprobada por el usuario)
- **Elegida: fija en el borde superior de la ventana** (`position:fixed`,
  `top: env(safe-area-inset-top)`, bajo la zona segura y por encima de la cabecera), visible en todas
  las vistas. Se ve aunque se haya desplazado la lista, que es lo que piden RF-12 y C-12.
- **Descartada: pegada al borde inferior de la cabecera** (dentro de la cabecera, que ya es fija).
  También se ve siempre, pero queda entre la cabecera y el contenido, no en el «borde superior».
- **Descartada: arriba de la página, en el flujo.** Se va con el desplazamiento: con la lista bajada
  no se ve.

## 7. Estrategia de tests

Comando de tests (de `CLAUDE.md`), desde la raíz:
`~/.hermes/venv/Scripts/python.exe -m unittest discover -s tests` (y con `-W error::SyntaxWarning`).

### 7.1 Automáticos, sin red ni modelo real (`tests/test_taskedit.py`, con un modelo simulado como el de `tests/test_core.py`)
| Test | RF |
|---|---|
| `scoped_category`: sin ámbito; tarea nueva; paso de tarea nueva; paso de tarea existente | RF-6, RF-11 |
| Desde «casa» con el modelo proponiendo «trabajo» y pasos: tarea y pasos en «casa»; `created` trae sus números | RF-6 |
| Texto que nombra otra categoría («comprar tóner en trabajo», modelo en «trabajo»): queda en «casa» | RF-6 |
| Seguimiento «espero que Juan mande el contrato» desde «casa»: tarea `waiting` en «casa» | RF-6 |
| Modelo caído desde «casa»: la tarea guardada tal cual queda en «casa» | RF-6 |
| Pasos para una tarea existente de «finanzas» desde «casa»: pasos en «finanzas», nada cambia de categoría | RF-11 |
| Completar o editar una tarea existente desde «casa»: misma respuesta que sin categoría, categorías intactas | RF-11 |
| Dato para recordar (no crea tareas) y pregunta (conversación) desde «casa»: misma respuesta, `created` vacío | RF-11 |
| Crear tarea y además otra cosa en el mismo envío: solo lo creado recibe la categoría | RF-11 |
| Categoría no configurada (o vacía): error exacto de RF-32, sin tareas y sin llamar al modelo | RF-32 |
| Respuesta a «¿Para cuándo la dejo?» desde la caja de arriba: lo que se crea va en la categoría del modelo; «mejor ponla en trabajo» cambia la de la tarea creada desde la tarjeta | RF-35, RF-6 |
| Caja de arriba: devuelve `created` y respeta la categoría del modelo | RF-33, RF-5 |
| Dos hilos a la vez (con eventos para forzar el cruce), uno con ámbito «casa» y otro sin él: cada tarea en la suya | RF-15, RF-6 |
| Endpoint: `say` con `category` por HTTP con Origin y token → 200 y tarea en esa categoría; sin token → 403 como hoy | RNF-2 |

`tests/test_page_texts.py`: los textos de 5.7 que genere el script, en `TEXTOS_SPEC_002` (RNF-3).
`tests/test_design_tokens.py` sin cambios: debe seguir en verde con E8 y E9 en `docs/design.md`.

Interpretación de RNF-5 (confirmada por el usuario): «recordatorio» es lo que Hermes guarda fuera
de la tabla de tareas (dato para recordar, fecha, hábito) y no recibe categoría. Un «recuérdame X a
las 5» creado desde una tarjeta crea una tarea con aviso: es una tarea nueva y recibe la categoría
de la tarjeta.

### 7.2 Interfaz (RNF-6)
- Con la demo de datos ficticios `tests/browser/demo_server.py --simular` en el puerto 47823 (P2 de
  `MEMORY.md`), sin parar el Hermes real. El modelo simulado: un texto con «lento» tarda 25 s; con
  «falla» da un error; con «pregunta» contesta conversando; cualquier otro crea una tarea en
  «trabajo» (para ver que la tarjeta la fija).
- Con el MCP de Playwright, a 375×812, 1280×800 y 800×900, en claro, en oscuro y con reducir
  movimiento, revisando la consola y las peticiones fallidas: «+» en tarjetas desplegadas y
  minimizadas y no en «Terminadas» ni en categorías no configuradas; teclado (Tab, Enter, Espacio,
  Escape); espera larga; envíos simultáneos; fallo con el campo abierto y cerrado; corte de conexión
  (parando la demo con `--parar-con` durante un envío «lento»); barra en otras vistas; cierre al
  abrir otra tarjeta, al filtrar, al pasar a «Terminadas» y al cambiar de vista; campo reabierto con
  su envío en curso; foco tras los cierres que no hace el usuario; refresco con el campo abierto;
  línea «No se ve con el filtro actual.» desde la caja de arriba y desde una tarjeta, y su ausencia
  fuera de la Lista; categoría borrada en Ajustes con el campo abierto (error sin prefijo y con el
  texto enviado).
- Medición con `tests/browser/medir.js` (contraste, zonas pulsables, desbordes).
- Después, en la copia real (http://127.0.0.1:47822): una tarea ficticia desde el «+», comprobar su
  categoría, borrarla y reiniciar Hermes con `schtasks /End` y `schtasks /Run` (`MEMORY.md`). Solo se
  informan cantidades.

## 8. Cobertura de RF

| RF | Dónde |
|---|---|
| RF-1, RF-2, RF-3, RF-25, RF-36 | 4.2 `renderTasks` (cabecera con «+»); 5.2 |
| RF-4, RF-8, RF-26, RF-27, RF-28, RF-29 | 4.2 campo de categoría; 5.3 |
| RF-5 | `taskedit._say` (orden normal, 500 caracteres); 4.2 `submit` |
| RF-6, RF-11 | `store.new_tasks` + `scoped_category`; 7.1 |
| RF-7 | 4.2 `submit` (vacío) |
| RF-9 | sin cambio: sin tarjeta no hay «+» (`renderTasks` como hoy) |
| RF-10 | D-5; 4.2 `renderTasks` y `reconciliar` |
| RF-12, RF-20 | `#loadbar`; 5.4; D-7, D-8 |
| RF-13, RF-14, RF-16 | 4.2 `pintar` y temporizador; 5.5 |
| RF-15 | 4.2 `sends` (uno por campo de origen); aislamiento por hilo en el servidor |
| RF-17, RF-18, RF-31, RF-34 | 4.2 `submit` (éxito y fallo); D-6; 5.6 |
| RF-19 | solo `submit` toca `sends`; el botón de hablar y las demás acciones no |
| RF-21, RF-22, RF-23 | 5.2 a 5.5 (contrastes, anchos, zonas) |
| RF-24 | sin interruptor; la vista Tareas ya se apaga en Ajustes |
| RF-30 | 4.2 `reconciliar` y `showView` |
| RF-32 | `taskedit._say`; D-4 |
| RF-33 | D-3; `hiddenByFilter` con `stateMatcher` |
| RF-35 | ámbito solo en el envío de la tarjeta; el campo se cierra al terminar bien |
| RNF-1, RNF-2 | mismo `handle_text` y misma ruta protegida (D-1) |
| RNF-3 | 5.7; `TEXTOS_SPEC_002` |
| RNF-4 | todo en línea en `PAGE` |
| RNF-5, RNF-6, RNF-7 | apartado 7 |

## 9. Constitución y preguntas para el usuario

**Constitución:** no se viola ningún principio.
- 1 (stack mínimo): sin dependencias ni servicios nuevos.
- 2 (la spec manda): todo sale de la spec aprobada.
- 3 (lógica separada): la regla de la categoría vive en `taskedit.py` y `store.py`; `status.py`
  solo presenta y llama (la regla del filtro de RF-33 es de presentación y la spec la asigna a la
  página). Interruptor: RF-24 lo justifica (mejora de la vista Tareas, que ya se apaga).
- 4 (tests): la lógica nueva lleva `unittest`. La interfaz se verifica con la demo en otro puerto
  (desviación P2 ya aceptada por el usuario, en `MEMORY.md`), porque RNF-6 pide respuestas simuladas
  que el Hermes real no puede dar; en 47822 se hace la comprobación final.
- 5 (datos): sin datos nuevos ni servicios externos; el texto lo interpreta el mismo camino que la
  caja de arriba (RNF-1).
- 6 (idioma): textos en español.

**Choque con `docs/design.md` (no con la constitución), aprobado por el usuario:** la animación en
bucle de más de 300 ms (excepción E8) y la barra en verdín contra el principio 1 (excepción E9, D-7).

**Preguntas que pide `CLAUDE.md` («pregunta antes»), respondidas y aprobadas por el usuario:**
- Archivos nuevos: **ninguno**.
- Dependencias nuevas: **ninguna**.
- Formato de los datos guardados: **no cambia** (ni tablas ni columnas). La respuesta JSON de la
  acción `say` gana el campo `created`; no se guarda.
- Archivos existentes que se modifican: `hermes/store.py`, `hermes/taskedit.py`, `hermes/status.py`
  y `tests/test_taskedit.py`, y fuera del código de Hermes `tests/browser/demo_server.py` (opción
  `--simular`), `tests/test_page_texts.py` y `docs/design.md` (E8 y E9).
