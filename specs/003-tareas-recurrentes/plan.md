# Plan — Spec 003: Tareas recurrentes (y «repetir» pasa a «Insistir»)

Estado: borrador · Parte de `spec.md` (Estado: aprobada) y de `clarify.md` (ronda 1, todo resuelto).

Las preguntas P1 a P4 que surgieron al redactar el plan ya las decidió el usuario (opción
recomendada en todas) y están en la spec como RF-69, RF-70, RF-71 y RF-58 ajustado (apartado 9). Las
marcas «(P1)» a «(P4)» del texto remiten a esas decisiones.

## 1. Resumen

- **Parte A (Insistir):** solo textos e icono. El dato guardado no cambia de nombre
  (`tasks.repeat_minutes`, `HERMES_REPEAT_QUIET`), así que las tareas que ya insistían siguen igual
  (RF-7). «/insistir» es el comando nuevo y «/repetir» queda como alias.
- **Parte B (recurrentes):** dos módulos nuevos. `recurrence.py` es lógica pura: fechas, reglas,
  frases y textos. `recurring.py` hace la E/S: base de datos, ganchos del asistente, ciclo del
  scheduler, botones y acciones de la página. Una serie vive en la tabla nueva `series` (plantilla
  incluida). Cada copia es una tarea normal con dos columnas nuevas: `series_id` (vínculo) y
  `all_day` (copia con solo el día).
- **Parte C (resumen apagable):** `HERMES_SUMMARY_TIME` pasa de `time` a `time_off`, como el «Cierre
  del día». La última hora configurada se guarda en `kv` para usarla con el resumen apagado (RF-62).
- **Sin dependencias nuevas** ni tecnología nueva. No hace falta tocar `.gitignore`.
- **Seguridad de la página sin cambios:** las acciones nuevas van por la ruta `/tasks`, que ya
  existe (POST con Origin y token). No se añade ninguna ruta ni se toca la lista de rutas permitidas.

## 2. Archivos y responsabilidades

### 2.1 Archivos nuevos (crearlos requiere la aprobación del usuario)

| Archivo | Responsabilidad | RF |
|---|---|---|
| `hermes/recurrence.py` | **Lógica pura, sin E/S ni reloj propio.** Tipos `Rule`, `Parsed`, `AskDays` y `RuleProblem`. Fechas de una serie, primera aparición, la siguiente tras cerrar una copia, aparición pendiente (también con Hermes apagado), reanudar, recálculo al editar, días 29 a 31, intervalo legible, texto de estado de la fila, interpretación de la frase (periodicidad, equivalencias, modo, fecha límite relativa y límites), validación del formulario, reconocimiento de respuestas sin botones e instantes de una copia (aviso, vencimiento y comienzo de Insistir). | RF-9, RF-10, RF-12, RF-16, RF-17, RF-19 a RF-23, RF-27, RF-28, RF-32, RF-34, RF-42, RF-43, RF-45, RF-58, RF-59, RF-63 a RF-65 |
| `hermes/recurring.py` | **E/S de las recurrentes.** Clase `Recurring(store, assistant, config, now, reply)`: crear la serie desde una frase o desde el formulario; hacer aparecer copias; cerrar, reabrir, cancelar y editar copias; preguntas con y sin botones; ciclos del scheduler (aparición y mensajes); datos y acciones de la página; marca 🔁 para las vistas. Solo usa `store.py` para los datos y los ganchos del asistente para engancharse. | RF-8, RF-11, RF-13 a RF-15, RF-17 a RF-50, RF-55 a RF-57, RF-64 a RF-68 |
| `tests/test_recurrence.py` | Tests de la lógica pura (apartado 7). | RNF-4 |
| `tests/test_recurring.py` | Tests de integración con SQLite en memoria, modelo falso y reloj fijo (apartado 7). | RNF-4 |

### 2.2 Archivos modificados

`(compartido)`: lo tocan casi todas las funciones o es migración o configuración global. Las tareas
que lo toquen van con `Paralelo: no` y en serie.

| Archivo | Cambio | RF |
|---|---|---|
| `hermes/store.py` (compartido: migración) | Tabla `series`. Columnas `tasks.series_id` y `tasks.all_day`. Campos nuevos de `Task` y `overdue_from` en las copias con solo el día. `due_unnotified` deja fuera `all_day`. `update_task` admite `series_id` y `all_day` y, al cambiar `due_at` sin decir `all_day`, pone `all_day = 0`. Métodos CRUD de series (`add_series`, `get_series`, `series_list`, `update_series`, `delete_series`, que desvincula las copias) y `scope_category()` (categoría del ámbito `new_tasks` en curso). | RF-18, RF-19, RF-25, RF-26, RF-35, RF-46, RNF-3 |
| `hermes/assistant.py` | Textos de Insistir (🔔, ayuda, «/insistir» y el alias «/repetir», mensajes de Insistir). `format_due` y `format_when` sin hora para `all_day`. Ganchos genéricos nuevos: `create_hooks`, `cancel_guards`, `finish_hooks`, `edit_hooks`, `answer_hooks` y `task_mark`. Canal de la orden (`ContextVar`: `telegram`, `page`, `home`) como argumento de `handle_text`. `Reply.awaits_answer`. `_finish` y `_confirm_bulk_cancel` avisan a `finish_hooks`. | RF-1 a RF-5, RF-24, RF-33, RF-36, RF-39, RF-48, RF-56, RF-65, RF-66 |
| `hermes/llm.py` | Instrucción y ejemplos del prompt para las frases con periodicidad: `create_task`, `title` sin la periodicidad, `time` como hora de aviso y `repeat_minutes` solo para minutos u horas. Sin campos nuevos en el esquema. | RF-8, RF-12, RF-13 |
| `hermes/spoken.py` | «Te lo voy a repetir…» pasa a «Te voy a insistir…». | RF-1 |
| `hermes/scheduler.py` | `always_ticks`, que corren **antes** del corte de «No me molestes» (RF-68). Hábitos con 🌱. Resumen apagable: no se envía si está apagado. `summary_hour(config, store)` da la hora efectiva (RF-62) y la última hora se recuerda en `kv`. El texto de Insistir usa 🔔. | RF-2, RF-51, RF-60 a RF-62, RF-68 |
| `hermes/config.py` (compartido: configuración global) | `summary_enabled` (con `HERMES_SUMMARY_TIME` vacío o `off`, `False`, y `summary_time` toma la hora por defecto). `recurring_enabled` (`HERMES_RECURRING`). | RF-49, RF-60 |
| `hermes/settings.py` (compartido: configuración global) | «Resumen de la mañana» pasa a `time_off` con «Vacío para apagarlo.». «No repetir avisos entre» pasa a «No insistir entre» (misma clave y mismo valor). Interruptor «Tareas recurrentes» en Funciones, `live`. `LIVE_FIELDS` + `summary_enabled`, `recurring_enabled`. | RF-6, RF-49, RF-60 |
| `hermes/extras.py` | «🔁 Hábito creado» pasa a «🌱 Hábito creado». | RF-51 |
| `hermes/taskedit.py` | Canal `page` en `_say` y `awaits` en la respuesta. En `_edit`, `scope` («once» o «forward») para las copias, el día sin hora (`due_day`) y la comprobación de «Esa tarea ya cambió». `_delete` rechaza una copia activa (la página usa `copy_cancel`). `_reopen` avisa a `reopen_hooks`. Las acciones `series_*`, `copy_cancel` y `question_expired` pasan a `Recurring.apply`. | RF-14, RF-29, RF-33, RF-38, RF-40, RF-65, RF-67 |
| `hermes/homevoice.py` | Tras una respuesta con `awaits_answer`, escucha la siguiente frase sin palabra de activación durante 120 s. Si no llega, dice el texto de vencimiento. Usa el canal `home`. | RF-36, RF-39, RF-65 |
| `hermes/pagevoice.py` | Canal `page` y `awaits` en el resultado. | RF-36, RF-39, RF-65 |
| `hermes/search.py` | «¿Qué sabes de…?»: la marca de la copia («🔁 cada 5 días») con un `mark` inyectado. | RF-48 |
| `hermes/dayplan.py` | «Planear mi día»: la marca de la copia con un `mark` inyectado. | RF-48 |
| `hermes/bills.py` | Los avisos usan la hora efectiva del resumen (`after` inyectado), para no cambiar de hora con el resumen apagado (P1). | RF-62, RF-69 |
| `hermes/status.py` (compartido) | Interfaz (apartado 6): sección Recurrentes, formulario de la serie, diálogo de elección, marcas 🔁 🔔, copias con solo el día, textos de Insistir en el editor, `scope` al guardar una copia y aviso de pregunta vencida. `act()` añade `field` a la respuesta de error si la excepción lo trae (RF-59). Sin tocar Host, Origin, token, sesiones ni la lista de rutas. | RF-1, RF-2, RF-15, RF-33, RF-38, RF-42 a RF-48, RF-52 a RF-54, RF-58, RF-59 |
| `hermes/__main__.py` (compartido) | Crea `Recurring` y lo engancha: ganchos del asistente, `always_ticks`/`extra_ticks`, botones, `TaskEditor.recurring`, `reopen_hooks`, `mark` de `search` y `dayplan`, `after` de `bills`, y la fuente `tasks` con `{**tasks_snapshot(...), **recurring.snapshot()}`. | todos los de la parte B |
| `evals/eval_intents.py` | `ROUTE_CASES`: al menos 4 frases de recurrente, Insistir, hábito y pago, con los casos límite de RNF-5. Se miden con el mismo orden de lectura de Hermes. | RNF-5 |
| `tests/browser/demo_server.py` | Demo con series ficticias (en curso, en pausa, con copia activa y con solo el día) para el checkpoint visual y la verificación. | RNF-6 |
| `tests/test_core.py`, `tests/test_spoken.py`, `tests/test_v2.py`, `tests/test_settings.py`, `tests/test_taskedit.py`, `tests/test_status.py`, `tests/test_homevoice.py`, `tests/test_pagevoice.py`, `tests/test_bills.py`, `tests/test_dayplan.py`, `tests/test_followup.py`, `tests/test_search_links.py` | Se ajustan a los textos nuevos y se añaden casos (apartado 7). | RNF-4, RNF-9 |
| `tests/test_page_texts.py` | `RENAMES` para los textos retirados de Insistir (el viejo no puede seguir en la página, lo que comprueba RF-1) y `TEXTOS_SPEC_003` con los textos visibles nuevos. | RF-1, RNF-8 |
| `docs/design.md` | Componentes nuevos (sección Recurrentes, fila de serie, formulario, selector de días, diálogo de elección) y las excepciones que se aprueben. | RNF-6 |

## 3. Datos y migración compatible (RNF-3)

Todo se hace en `Store.__init__`, como las migraciones de hoy (`CREATE TABLE IF NOT EXISTS` y
`ALTER TABLE … ADD COLUMN` si falta). No se renombra ni se borra nada.

```sql
CREATE TABLE IF NOT EXISTS series (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    urgency TEXT NOT NULL CHECK (urgency IN ('baja', 'media', 'alta')),
    steps TEXT NOT NULL DEFAULT '[]',          -- JSON: lista de títulos de pasos (máx. 15)
    kind TEXT NOT NULL CHECK (kind IN ('days', 'weeks', 'weekdays', 'monthday')),
    every INTEGER NOT NULL,                    -- N: días, semanas o meses
    weekdays TEXT,                             -- "0,3" (lunes = 0), solo en weekdays
    month_day INTEGER,                         -- 1..31, solo en monthday
    mode TEXT NOT NULL CHECK (mode IN ('completion', 'fixed')),
    remind_at TEXT,                            -- "HH:MM" o NULL (copia con solo el día)
    deadline_days INTEGER,                     -- 0..30 o NULL
    repeat_minutes INTEGER,                    -- Insistir de la plantilla o NULL
    anchor TEXT NOT NULL,                      -- AAAA-MM-DD: referencia de RF-28 / RF-43
    next_on TEXT,                              -- AAAA-MM-DD: próxima aparición si no hay copia activa
    paused INTEGER NOT NULL DEFAULT 0,
    last_copy_id INTEGER,                      -- copia más reciente (RF-29)
    last_copy_on TEXT,                         -- su fecha (RF-43, fecha fija)
    last_closed_on TEXT,                       -- día en que se completó o se canceló «Solo esta vez»
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
-- En tasks, añadidas si faltan:
--   series_id INTEGER          (NULL = tarea normal o copia desvinculada; solo en la principal, no en los pasos)
--   all_day INTEGER NOT NULL DEFAULT 0   (1 = copia con solo el día: due_at = 00:00 local de su fecha)
```

- **Tareas, pasos e Insistir de antes:** quedan intactos. `series_id` es NULL y `all_day` 0, así que
  se comportan como hoy. `repeat_minutes` sigue siendo el dato de Insistir (propuesta del usuario: no
  renombrarlo) y `HERMES_REPEAT_QUIET` conserva su clave y su valor (RF-6, RF-7).
- **Hábitos y pagos:** sin cambios de datos.
- **Hora del resumen:** `HERMES_SUMMARY_TIME=07:30` sigue siendo válido con `time_off`, así que el
  resumen sigue encendido a su hora. Sin la variable, la hora por defecto sigue siendo 07:30. El
  primer ciclo del scheduler guarda esa hora en `kv['summary_last_time']`, y desde ahí se actualiza
  mientras el resumen esté encendido (RF-62).
- **Claves `kv` nuevas:** `summary_last_time` (HH:MM), `recurring_enabled_seen` («1»/«0», para
  detectar que se volvió a encender el interruptor), `recurring_question` (JSON de la pregunta sin
  botones pendiente: canal, tipo, tarea, cambios, borrador y vencimiento), `recurring_edit:<id>`
  (cambios de una edición por Telegram, para «También las próximas») y `recurring_morning_date`
  (mensaje de RF-55 ya enviado hoy).
- **Borrar una serie** (`delete_series`): `UPDATE tasks SET series_id = NULL WHERE series_id = ?` y
  `DELETE FROM series WHERE id = ?`, en una transacción. Las copias en Terminadas quedan sin vínculo
  ni 🔁 y la plantilla no queda guardada (RF-25, RF-35, RF-46, privacidad).
- **Sin vuelta atrás automática:** una versión anterior de Hermes ignora la tabla y las columnas
  nuevas (SQLite lo tolera). Las copias se verían como tareas normales y no aparecerían copias nuevas.

## 4. Lógica pura (`hermes/recurrence.py`)

Sin base de datos, sin reloj (recibe `today` y `now`) y sin red. Fechas como `date` y horas como
`time`. `add_months` se reutiliza de `bills.py`, que también es puro.

```python
@dataclass(frozen=True)
class Rule:
    kind: str                 # days | weeks | weekdays | monthday
    every: int                # N
    weekdays: tuple[int, ...] # solo weekdays (lunes = 0)
    month_day: int | None     # solo monthday
    mode: str                 # completion | fixed
    anchor: date              # referencia de RF-28 (primera copia) o de RF-43

LIMITS = {"days": (1, 365), "weeks": (1, 52), "weekdays": (1, 52), "monthday": (1, 12)}
DEADLINE_DAYS = (0, 30)
```

### 4.1 Fechas de la serie

```
es_fecha(rule, d):
    days      (fixed): (d - anchor).days >= 0 y % N == 0
    weeks     (fixed): (d - anchor).days >= 0 y % (7·N) == 0
    weekdays:          d.weekday() in weekdays y ((lunes(d) - lunes(anchor)).days // 7) % N == 0 y d >= lunes(anchor)
    monthday:          meses(anchor → d) >= 0 y % N == 0 y d.day == min(month_day, último_día(d.mes))   # RF-28

siguiente(rule, desde, incluido) -> date: primera d (>= desde si incluido; > desde si no) con es_fecha.
    days/weeks: aritmética directa; weekdays: avanza día a día (máx. 7·N+7); monthday: mes a mes con add_months.
ultima_entre(rule, a, b) -> date | None: la fecha más reciente de [a, b] (RF-27).
```

### 4.2 Ciclo de vida

```
primera_aparicion(rule_sin_anchor, hoy) -> (anchor, fecha)                      # RF-17, RF-28
    days/weeks: anchor = hoy; fecha = hoy                                         (aparece al crearla)
    weekdays:   anchor = lunes(hoy); fecha = siguiente(rule, hoy, incluido)
    monthday:   anchor = primer_día_del_mes(fecha); fecha = siguiente(rule, hoy, incluido)
                ("cada N meses" sin día: month_day = hoy.day, así que fecha = hoy)

tras_cerrar(rule, dia_cierre) -> next_on                                          # RF-22, RF-23, RF-34
    completion: dia_cierre + N días (weeks: + 7·N)
    fixed:      siguiente(rule, dia_cierre, incluido=False)

aparicion_pendiente(rule, next_on, hoy, hay_activa, pausada, encendido) -> date | None   # RF-20, RF-21, RF-27, RF-44, RF-50
    si pausada o no encendido o hay_activa o next_on es None o next_on > hoy: None
    completion: next_on                              (fecha en que tocaba, aunque haya pasado)
    fixed:      ultima_entre(rule, next_on, hoy)     (la más reciente de las que pasaron)

al_reanudar(rule, next_on, hoy, hay_activa) -> next_on                            # RF-45 (también al volver a encender, RF-50)
    fixed sin activa:  siguiente(rule, hoy, incluido=True)
    fixed con activa:  next_on sin cambio (se calcula al cerrarla; la fila muestra proxima(rule, hoy))
    completion:        max(next_on, hoy) si next_on; si no, None (activa: se calcula al cerrarla)

al_editar(regla_nueva, last_copy_on, last_closed_on, hay_activa, tuvo_copias, hoy) -> (anchor, next_on)   # RF-43
    si no tuvo_copias: primera_aparicion(regla_nueva, hoy)                         (D-4)
    fixed:      anchor = referencia de RF-28 tomada de last_copy_on;
                next_on = None si hay_activa; si no, siguiente(regla_nueva, last_copy_on, incluido=False)
    completion: anchor = last_copy_on;
                next_on = None si hay_activa; si no, last_closed_on + N (o 7·N)
    si next_on < hoy: (P2, RF-70) next_on = hoy
# Tras guardar (series_update): si la serie está en curso, sin copia activa y next_on == hoy,
# appear(serie, hoy, por_usuario=True) en el mismo momento (RF-17, RF-70, RF-57; ⏰ según RF-71).

proxima(rule, hoy) = siguiente(rule, hoy, incluido=False)                         # «vuelve el…» con copia activa (RF-42)
```

### 4.3 Instantes de una copia

```
instantes(fecha, remind_at, deadline_days, tz) -> (due_at, all_day, deadline_at)      # RF-18, RF-19
    due_at = combine(fecha, remind_at or 00:00, tz); all_day = remind_at is None
    deadline_at = combine(fecha + deadline_days, 23:59, tz) si deadline_days no es None   (vence al final del día)

inicio_insistir(fecha, hora_resumen, creada_en, tz) -> datetime                         # RF-32 (copia sin hora)
    max(combine(fecha, hora_resumen, tz), creada_en)
```

### 4.4 Textos

- `interval_text(rule)`: «cada día», «cada 5 días», «cada semana», «cada 2 semanas», «lunes y
  jueves», «de lunes a viernes», «sábado y domingo», «martes cada 2 semanas», «el 1 de cada mes»,
  «el 15 cada 3 meses», «el 10 cada 12 meses».
- `mode_text(rule)`: «desde que se completa» | «fecha fija».
- `state_text(rule, paused, next_on, active_on, hoy)` (RF-42): «En pausa» | «Vuelve el jue 12 nov» |
  «Activa desde lun 3 nov · vuelve el lun 10 nov» (fixed) | «Activa desde lun 3 nov · vuelve 5 días
  después de completarla» (completion; «N semanas» si el intervalo es en semanas).
- `short_day(d)`: «jue 12 nov», con los nombres de `llm.DAY_NAMES`/`assistant.MONTHS` en tres letras.

### 4.5 Frases (RF-8 a RF-13, RF-16, RF-63, RF-64)

`parse(text) -> Parsed | AskDays | RuleProblem | None`, con expresiones regulares sobre el texto en
minúsculas y sin tildes. Es local y determinista, como `repeat_in_text` hoy (RNF-1).

```
None                si no hay periodicidad de días o más (solo minutos u horas: Insistir, RF-12).
AskDays             «dos veces por semana» sin días (RF-64).
RuleProblem(texto)  periodicidad reconocida fuera de límites, «cada 0 días», día 35, fecha límite relativa
                    fuera de 0 a 30 (RF-16). El texto explica lo admitido, con un ejemplo.
Parsed(kind, every, weekdays, month_day, mode, deadline_days, span)
    Equivalencias (RF-63): «cada año» = monthday cada 12; «cada quincena» = weeks 2; «cada dos días» = days 2;
      «todos los días» y «cada día» = days 1; «entre semana» y «de lunes a viernes» = weekdays 0-4;
      «los fines de semana» = weekdays 5,6; «<día> por medio» = weekdays [día] cada 2.
    Modo (RF-10): «desde que la haga» o «desde que lo complete» = completion; «aunque se me pase» o
      «fecha fija» = fixed; sin decirlo = completion en days/weeks; weekdays/monthday = siempre fixed.
    Fecha límite relativa: «vence N días después (de aparecer)», «vence el mismo día» = 0.
    span: tramo de la periodicidad para quitarlo del título si el modelo lo dejó.
```

- `answer_kind(text, kind)` (RF-65): en las preguntas de cancelar, «solo esta vez», «esta vez»,
  «solo esta» y «una vez» dan `once`; «para siempre», «siempre», «toda la serie» y «ya no» dan
  `forever`. En las de editar, «solo esta vez» da `once` y «también las próximas», «las próximas» y
  «todas» dan `forward`. Cualquier otra frase da `None`.
- `days_answer(text)` (RF-64): los días de la semana nombrados en la respuesta, o `None`.
- `rule_from_form(payload) -> FormRule` o `FormError(field, message)` (RF-58, RF-59). Título
  obligatorio. Intervalo obligatorio. En días de la semana, al menos un día. Límites de RF-9. Fecha
  límite de 0 a 30 o vacía. Categoría vacía: «personal» (P3, RF-58). Urgencia por defecto: «media». Modo:
  solo se acepta `completion` en days/weeks.

## 5. E/S y flujo (`hermes/recurring.py` y ganchos)

### 5.1 Ganchos nuevos del asistente (genéricos, se conectan en `__main__.py`)

| Gancho | Dónde se llama | Qué hace `Recurring` |
|---|---|---|
| `answer_hooks: list[(text, ref) -> Reply \| str \| None]` | Al principio de `_handle_text`, antes de comandos, extras y ganchos de texto | Atiende la respuesta a una pregunta sin botones del **mismo canal** y en plazo (RF-64, RF-65). `Reply`: era la respuesta. `str`: no lo era; se antepone esa nota («No cancelé nada.») y la frase se atiende como orden normal. |
| `create_hooks: list[(data, source, ref) -> Reply \| None]` | Al principio de `_create` | Si `parse(source)` da periodicidad y el interruptor está encendido, crea la serie (o pregunta los días, o explica el problema). |
| `cancel_guards: list[(task) -> Reply \| None]` | En `_finish(…, "cancelled")` de una tarea principal, salvo que se llame con `guarded=False` | Copia activa con el interruptor encendido: pregunta con botones (Telegram) o en texto o voz (página y casa). |
| `finish_hooks: list[(task, status, now) -> None]` | Tras cerrar una principal en `_finish` (también al completarse por su último paso) y en `_confirm_bulk_cancel` | `on_closed`: guarda `last_closed_on` y calcula `next_on` (RF-22 a RF-24, RF-34, RF-50, RF-66). |
| `edit_hooks: list[(task, changes) -> Reply \| None]` | En `_edit`, tras guardar | Si se cambió el título, la categoría, la urgencia o Insistir de una copia activa: pregunta «Solo esta vez / También las próximas» (RF-39). |
| `reopen_hooks: list[(task) -> None]` | En `TaskEditor._reopen` (también al reabrir la principal desde un paso) | `on_reopened`: la deja como activa o la desvincula (RF-29). |
| `task_mark: (task) -> str` | En `format_task` y `reminder_text` | « · 🔁 cada 5 días» si es copia vinculada y el interruptor está encendido (RF-48, RF-56). |

Canal: `handle_text(text, sent_at=None, spoken=False, channel="telegram")`. `homevoice` pasa
`"home"`; `pagevoice` y `taskedit._say` pasan `"page"`. Las notas de voz de Telegram siguen siendo
`"telegram"` (con botones).

### 5.2 Crear (RF-8 a RF-17, RF-57, RF-64)

```
create_hook(data, source, ref):
    si no config.recurring_enabled: return None                               # RF-50: sigue como tarea normal
    p = parse(source)
    si p es None: return None                                                  # solo minutos u horas: Insistir (RF-12)
    si p es RuleProblem: return Reply(p.texto)                                 # no crea nada (RF-16)
    si p es AskDays: guardar pregunta {canal, tipo: "days", borrador: data+source, vence: ahora+120 s}
                     return Reply("¿Qué días de la semana? Por ejemplo: «martes y viernes».", awaits_answer=True)
    plantilla = título (data.title sin p.span) · categoría = store.scope_category() or clean(data.category) or "personal"  # RF-14
                urgencia · pasos = clean_subtasks(data.subtasks) · remind_at = data.time · deadline_days = p.deadline_days
                repeat_minutes = repeat_in_text(source)                        # solo minutos u horas (RF-11, RF-12)
    (anchor, primera) = primera_aparicion(rule, hoy)
    serie = store.add_series(..., anchor, next_on = primera)
    si primera == hoy: appear(serie, hoy, por_usuario=True)                    # RF-17, RF-57
    return Reply(texto de RF-8: título, intervalo legible, modo, «Primera: hoy» o «Primera: jue 12 nov», pasos)
```

### 5.3 Aparecer (RF-18 a RF-21, RF-27, RF-44, RF-45, RF-50, RF-57, RF-68)

```
appear_tick(now):                                     # en scheduler.always_ticks: corre también con «No me molestes»
    encendido = config.recurring_enabled
    si encendido y kv[recurring_enabled_seen] == "0": para cada serie no pausada: next_on = al_reanudar(...)   # RF-45/RF-50
    kv[recurring_enabled_seen] = "1" if encendido else "0"
    para cada serie:
        fecha = aparicion_pendiente(rule, next_on, hoy, hay_activa, paused, encendido)
        si fecha: appear(serie, fecha, por_usuario=False)

appear(serie, fecha, por_usuario):
    (due_at, all_day, deadline_at) = instantes(fecha, remind_at, deadline_days, tz)
    copia = store.add_task(título, categoría, urgencia, due_at, "recurrente", now, repeat_minutes, deadline_at=deadline_at)
    store.update_task(copia.id, series_id=serie.id, all_day=all_day)
    para cada paso: store.add_task(paso, categoría, "media", None, ..., parent_id=copia.id)
    store.update_series(last_copy_id=copia.id, last_copy_on=fecha, next_on=None)
    si por_usuario y due_at <= now y no all_day: notified_at = now          # (P4, RF-71) no manda un ⏰ «atrasado» justo tras la respuesta
    # Sin mensaje al aparecer (RF-30, RF-57). El ⏰ de su hora lo manda _send_due_reminders (RF-56).
```

`hay_activa` = existe una tarea `pending`, sin borrar, con ese `series_id` y sin `parent_id`. Con
una serie y un solo escritor (el ciclo del scheduler o la acción del usuario, ambos con el candado de
`Store`), nunca hay dos (RF-26). La comprobación y la inserción van en el mismo bloque del candado.

### 5.4 Cerrar, reabrir, cancelar y editar

```
on_closed(task, status, now):                         # finish_hook; también con el interruptor apagado (RF-50)
    si task.series_id es None o la serie no existe: return
    store.update_series(last_closed_on = hoy, next_on = tras_cerrar(rule, hoy))   # cancelar cuenta como «Solo esta vez»
    (appear_tick la crea cuando toque; con el interruptor apagado no la crea)

on_reopened(task):                                    # RF-29
    serie = get_series(task.series_id)
    si serie y serie.last_copy_id == task.id: update_series(next_on=None)       # vuelve a ser la activa; se anula la siguiente
    si no: update_task(task.id, series_id=None)                                 # desvinculada, sin 🔁

cancel_guard(task):                                   # RF-33, RF-36
    si no es copia activa o no encendido: return None (se cancela; on_closed la cuenta como «Solo esta vez»)
    telegram: Reply("«X» es recurrente (🔁 cada 5 días). ¿La cancelo solo esta vez o para siempre?",
                    [[("Solo esta vez", "rcancel1:id"), ("Para siempre", "rcancelall:id")]])
    page/home: guardar pregunta {canal, "cancel", id, vence 120 s};
               Reply("¿Solo esta vez o para siempre?", awaits_answer=True, spoken=igual)

cancel_once(id) / cancel_forever(id):                 # botones, respuestas de texto y voz, copy_cancel de la página
    si no sigue siendo copia activa de una serie existente y en curso: Reply("Esa tarea ya cambió")   # RF-67
    once:    assistant._finish(id, "cancelled", guarded=False)               # on_closed calcula la siguiente (RF-34)
    forever: assistant._finish(id, "cancelled", guarded=False); store.delete_series(serie)   # RF-35
             Reply("🗑 Cancelada: X. La serie terminó: no vuelve más.")

edit_hook(task, changes):                             # RF-39 (Telegram, página en texto y voz en casa)
    si no es copia activa o no encendido o changes ∩ {title, category, urgency, repeat_minutes} vacío: None
    telegram: kv[recurring_edit:id] = changes; botones [("Solo esta vez", "redit1:id"), ("También las próximas", "reditall:id")]
    page/home: pregunta {canal, "edit", id, changes, vence 120 s}; texto «¿Solo esta vez o también las próximas?»
    forward(id): comprueba RF-67; update_series(campos de changes)           # nunca toca pasos ni fechas (RF-37, RF-40)

answer_hook(text, ref):                               # RF-64, RF-65
    q = kv[recurring_question]; si no hay, o es de otro canal: None
    borrar q
    si vencida: return "No cancelé nada." (cancel) | "El cambio quedó solo en esta tarea." (edit) | "No creé la recurrente." (days)
    k = answer_kind(text, q.tipo) o days_answer(text)
    si k: aplicar (cancel_once, cancel_forever, forward, crear con los días) y devolver Reply
    si no: devolver la nota de vencimiento como str → la frase se atiende como orden normal (D-2)
```

- **Página, botón de borrar de una copia activa (RF-33):** la página muestra el diálogo de elección
  y llama a `copy_cancel {id, scope: once|forever}`. Con el interruptor apagado no pregunta: muestra
  la confirmación de hoy y cancela como «Solo esta vez» (cancela, no borra: RF-33 con RF-50).
  `taskedit._delete` rechaza una copia activa con «Esa tarea ya cambió. Recarga la página.» como
  salvaguarda.
- **Editor de la página (RF-38):** si la tarea es copia activa y cambian el título, la categoría, la
  urgencia o Insistir, la página pregunta antes de enviar. `edit` lleva `scope`: con `forward`,
  `TaskEditor._edit` guarda en la copia y llama a `recurring.forward_changes`. Sin elección no se
  envía nada. Fecha, hora y vencimiento: sin pregunta (RF-40). En una copia con solo el día, el campo
  «Inicio» pasa a `type="date"` y se envía `due_day`, que conserva `all_day = 1`. Los pasos se editan
  como hoy, sin pregunta (RF-37, RF-41).
- **Posponer (RF-40):** los botones de hoy (`+1 h`, «Mañana», «Lunes») cambian `due_at`, así que
  `all_day` pasa a 0 y la copia toma esa hora, como cualquier tarea. Mientras siga activa no se crea
  otra copia (RF-21, RF-26).
- **Pregunta vencida en la página:** la respuesta de `say` o `speak` trae `awaits: true`. A los 120 s
  la página llama a `question_expired`, que solo contesta si la pregunta sigue pendiente, y muestra el
  texto en el aviso. Si la página se cerró, no se dice nada, pero tampoco se cancela nada (RF-65).
- **Voz en casa:** `HomeVoice._conversation`, si `reply.awaits_answer`: `record_utterance` con
  `start_timeout_frames = 1200` (120 s), sin pitido ni palabra de activación. Si llega una frase:
  `handle_text(..., spoken=True, channel="home")`. Si no llega: dice
  `recurring.expire_question("home")`.

### 5.5 Avisos, resumen e interruptor

- **Copias sin hora (RF-30):** `due_unnotified` las deja fuera (`all_day = 0` en la consulta), así que
  no hay ⏰ propio.
- **Resumen (RF-31, RF-48):** `build_summary` ya pone las tareas de hoy en «Hoy» y las de fecha pasada
  en «Atrasadas». `format_task` añade `task_mark` y `format_due` muestra solo el día en `all_day`.
  `Task.overdue_from` de una copia `all_day` es el final de su día, así que no sale atrasada el mismo
  día.
- **RF-55 y RF-32 (`message_tick`, en `extra_ticks`, después del corte de «No me molestes»):**
  ```
  hora = summary_hour(config, store)
  si encendido y no config.summary_enabled y now >= hoy@hora y kv[recurring_morning_date] != hoy:
      copias = pendientes con all_day y fecha == hoy
      si copias: send("🔁 Hoy te tocan:\n" + líneas «• título · 🔁 intervalo»)
      kv[recurring_morning_date] = hoy                               # un solo mensaje (RF-55)
  si no scheduler.in_quiet_hours(now):
      para cada copia pendiente all_day con repeat_minutes y notified_at NULL:
          si now >= inicio_insistir(fecha, hora, created_at): send(reminder_text(t, now, repeated=True)); notified_at = now
  ```
  Después, `_send_repeats` (sin cambios) sigue insistiendo cada N minutos con el horario «No insistir
  entre».
- **Resumen apagable (RF-60 a RF-62):**
  ```
  _send_summary_if_needed():
      si config.summary_enabled: kv[summary_last_time] = config.summary_time (si cambió)
      hora = summary_hour(config, store)   # encendido: su hora; apagado: kv o 07:30
      si now < hoy@hora o kv[SUMMARY_KEY] == hoy: return
      si config.summary_enabled: send(build_summary())
      kv[SUMMARY_KEY] = hoy                # (P1, RF-69) «ya pasó la hora del resumen»: Planear mi día y Correos siguen
  ```
- **Interruptor apagado (RF-50):** `create_hook` devuelve `None` (no se crea ninguna serie),
  `appear_tick` no crea copias, `task_mark` devuelve "", `cancel_guard` y `edit_hook` no preguntan,
  `message_tick` no envía RF-55, la página oculta la sección y las marcas. `on_closed` sigue
  calculando `next_on`.

### 5.6 Página: datos y acciones (por `/tasks`)

- **GET `/tasks`:** `{**tasks_snapshot(...), **recurring.snapshot()}`, con
  `recurring: {enabled, series: [...]}`. Cada serie lleva `id`, `title`, `category`, `urgency`,
  `steps`, `kind`, `every`, `weekdays`, `month_day`, `mode`, `remind_at`, `deadline_days`,
  `repeat_minutes`, `paused`, `interval_text`, `mode_text`, `state_text` y `next_sort`. Las tareas ya
  traen `series_id` y `all_day` (`asdict`).
- **POST `/tasks`** (mismas protecciones de hoy): `series_create`, `series_update`, `series_pause`,
  `series_resume`, `series_delete`, `copy_cancel`, `question_expired` y `edit` con `scope`. Errores de
  formulario: `FormError(ValueError)` con `field`, y `act()` lo devuelve como `{"error", "field"}`.

## 6. Interfaz

Plan de diseño de la sección Recurrentes y su formulario. Según RNF-6, se presenta al usuario antes de
construirlos. Sigue `docs/design.md` (aprobado) y la skill `sdd-design`; de las referencias se toman
principios, no copias.

### 6.1 Modo y principios
- **Modo:** Operar. Se consulta poco, se usa a ratos y desde el teléfono. Densidad útil y estados
  claros, sin movimiento nuevo.
- **Principios aplicados:**
  1. **Un acento.** El verdín solo en «Guardar» del formulario, en la selección (días elegidos,
     modo elegido) y en el foco. «Nueva» es secundario (`.ghost`): la acción principal de Tareas sigue
     siendo la caja de arriba.
  2. **Luminosidad, no tamaños.** Título 16/500 en `--ink`, intervalo y modo 13 px en `--ink-3`, estado
     14 px en `--ink-2`.
  3. **El estado vive en el glifo** (Linear, principio adoptado): columna fija con un glifo SVG de 16 px.
     Flechas en bucle en `--ink-2` = en curso; dos barras en `--ink-3` = en pausa, más el texto
     «En pausa» en 600. La fila nunca se pinta de color.
  4. **Sombra solo en lo que flota:** la sección es superficie con borde; solo el formulario y el
     diálogo de elección llevan `--shadow-float`.
  5. **El pulgar manda** (Linear, hoja inferior con filas a todo el ancho): a 375 px el formulario es
     hoja inferior con «Guardar» fijo al pie, y el diálogo de elección es una hoja con botones a todo el
     ancho, uno por fila.

### 6.2 Paleta, tipografía, espaciado y forma
- **Sin tokens nuevos.** Superficie `--surface`, borde `--line` (separadores) y `--line-strong`
  (controles), tintas `--ink`/`--ink-2`/`--ink-3`, `--accent`/`--accent-soft` en lo seleccionado y
  `--danger` en «Borrar serie», «Para siempre» y los errores de campo. Punto de categoría atenuado como
  en las tarjetas (E2 no aplica: es el `.dot` de siempre).
- **Tipografía:** Atkinson Hyperlegible Next. Título de la sección 20/600 (`--fs-lg`), filas 16/500,
  metadatos 13 px, estado 14/500, campos 16 px.
- **Espaciado:** `--sp-4` entre la sección y `#groups`, `--sp-3` de relleno en las filas, `--sp-2`
  entre los controles de un campo. Radios `--r-lg` (sección y diálogos) > `--r-md` (filas y botones) >
  `--r-sm` (chips de días).

### 6.3 Layout
- **Dónde:** un bloque propio, `<section id="recurring">`, **debajo de `#groups`** en la vista Tareas,
  en los modos Lista y Calendario y con cualquier filtro (las series no son tareas: los contadores y
  los filtros no las cuentan). Se oculta entero con el interruptor apagado.
  *Alternativa descartada:* un tercer botón «Recurrentes» junto a Lista/Calendario. Escondería las
  tareas al gestionar series y mezclaría los contadores y filtros, que no aplican a las series.
- **Cabecera** (como la de una tarjeta de categoría): botón de minimizar con «Recurrentes» y el
  contador («3 series»), y a la derecha «Nueva» (`.ghost`, con «+» en SVG y texto visible,
  `aria-label` «Nueva tarea recurrente»). Lo minimizado se recuerda en `localStorage`.
- **Fila de serie** (min. 44 px, separador `--line`):
  `[glifo] [título (2 líneas como máximo) / «● casa · cada 5 días · desde que se completa» / estado] [⏸/▶]`.
  El título es un botón que abre el formulario (`aria-label` «Editar serie <título>»). A la derecha va
  el botón de icono Pausar/Reanudar, de 44×44 (`aria-label` «Pausar serie <título>» / «Reanudar serie
  <título>»). «Borrar serie» está dentro del formulario, como «Borrar» en el editor.
  Orden: en curso por próxima aparición, después las pausadas y, a igualdad, por título.
- **375 px:** una columna, el estado baja a su línea y no hay desplazamiento horizontal
  (`min-width: 0`, `overflow-wrap: anywhere`). **1280 px:** la sección ocupa el ancho de la vista
  (`--w-page`); las filas, en una columna.
- **Formulario** (`<dialog id="series-form">`, comparte el estilo de `#editor`: hoja inferior a
  ≤ 640 px y diálogo centrado de `--w-col` en escritorio). Cabecera «Nueva tarea recurrente» o «Editar
  recurrente» y ✕ «Cerrar». Campos en este orden:
  1. Título.
  2. Categoría | Insistir (`row2`, como el editor). Insistir: «No insistir», «Insistir cada 15 min»…
  3. Urgencia (segmentado Baja/Normal/Urgente de hoy).
  4. **Cada cuánto** (`fieldset`): selector «Cada N días / Cada N semanas / Días de la semana / Un día del
     mes». Según el tipo, aparece el número N (con su unidad), siete botones de día L M X J V S D con
     `aria-pressed` y `aria-label` del día completo (44×44, con salto de línea si el texto está al 200 %)
     y «Cada N semanas», o «Día» (1–31) y «Cada N meses».
  5. **Modo** (segmentado «Desde que se completa / Fecha fija»). En días de la semana y día del mes,
     «Desde que se completa» queda desactivado y una línea de ayuda dice «Estos intervalos van siempre
     en fecha fija.».
  6. Hora de aviso (`type="time"` + «Sin hora»; ayuda: «Sin hora, sale en el resumen de la mañana.»).
  7. Fecha límite (número 0–30 + «días después de aparecer» + «Sin fecha límite»).
  8. Pasos (la misma lista del editor; se guardan con la plantilla).
  9. Pie fijo: «Borrar serie» (`.danger`, solo al editar) y «Guardar» (principal).
- **Diálogo de elección** (`<dialog id="choice">`, para RF-33 y RF-38): la pregunta en 16 px y botones
  a todo el ancho, uno por fila a 375 px y en fila en escritorio. Cancelar: «Solo esta vez»
  (`.ghost`), «Para siempre» (`.danger`), «No» (`.ghost`). Editar: «Solo esta vez» (`.ghost`) y
  «También las próximas» (principal). ✕ «Cerrar» arriba. Las etiquetas llevan el título
  (`aria-label` «Cancelar solo esta vez Regar las plantas», etc., RF-52). Borrar una serie usa `ask()`
  de hoy: «¿Borrar la serie «X»? No saldrán más copias; la que esté pendiente se queda como tarea
  normal.», con «Borrar».

### 6.4 Marcas en las tareas
- Copia activa: etiqueta `tag` «🔁 cada 5 días» en `metaLine`. En Terminadas, solo «🔁» si sigue
  vinculada. Sin la marca si se desvinculó o si el interruptor está apagado.
- Insistir: «🔔 cada 30 min» donde hoy va «🔁 cada 30 min» (tarjeta y Terminadas). El ⏰ del aviso no
  cambia.
- Copia con solo el día: «Hoy», «Mañana» o «jue 12 nov», sin hora. Vencida desde el final de su día.
  Cuenta en «Para hoy» si su día es hoy.

### 6.5 Movimiento
Ninguno nuevo. El formulario y el diálogo usan las transiciones de los diálogos de hoy (`opacity` +
`scale(.98)`; hoja inferior con `translateY`, `--dur-3`). Con reducir movimiento, solo opacidad. Las
filas, los cambios de pausa y los días elegidos van sin animación.

### 6.6 Estados
- **Carga:** la sección llega con `/tasks`. Mientras carga, el esqueleto de Tareas de siempre; la
  sección no se dibuja hasta tener datos.
- **Vacío (RF-47):** `.empty-state` dentro de la sección: «Todavía no tienes tareas recurrentes.» y
  «Escribe, por ejemplo, «cada lunes sacar la basura», o crea una con Nueva.», con «Nueva» en la
  cabecera.
- **Error:** sin conexión, la franja «Hermes no responde» de siempre. En el formulario (RF-59), cada
  campo inválido lleva borde `--danger`, `aria-invalid`, un texto de 14 px en `--danger` debajo
  (`aria-describedby`) que dice qué falta o el rango, y el foco va al primero. Si el error llega del
  servidor, se ubica por su `field`. Las acciones tardías muestran en el aviso «Esa tarea ya cambió».
- **En curso:** «Guardar» con `aria-busy` (como el editor).

### 6.7 Teclado y accesibilidad (RF-52 a RF-54)
- Orden de tabulación = orden visual. Todos los controles son `<button>` o campos nativos (Enter y
  Espacio).
- Los diálogos abren con `openDialog` (el foco entra) y cierran con Escape o ✕. `returnFocus` devuelve
  el foco al control que los abrió, buscándolo por `data-focus` si la lista se volvió a dibujar
  (`s<id>`, `pause:s<id>`, `new-series`).
- Contraste: solo tokens ya medidos en `docs/design.md`. Iconos SVG en `--ink-2`/`--ink-3` (≥ 3:1).
  Foco con anillo de 2 px.
- Zona de 44×44 px a ≤ 640 px o con puntero táctil, y 32 px de alto con ratón.

### 6.8 Textos visibles nuevos
Se registran en `TEXTOS_SPEC_003` de `tests/test_page_texts.py`. Los de Insistir viejos («Repetir el
aviso», «No se repite», «Cada 15 min», «Cada 30 min», «Cada hora», «Cada 2 h», «Cada 3 h», «Cada
4 h», «Cada 6 h», «Cada 12 h», «Una vez al día») van en `RENAMES`, que ya comprueba que el viejo no
siga en la página. En Ajustes, «No repetir avisos entre» pasa a «No insistir entre» y su ayuda a
«Insistir descansa en este horario.».

### 6.9 Textos de Telegram y voz (decididos en el plan)

| Momento | Texto |
|---|---|
| Serie creada (RF-8) | «🔁 Listo, nueva recurrente: X\ncada 5 días · desde que se completa\nPrimera: hoy (ya está en tus pendientes).» / «Primera: lun 10 nov.» + pasos |
| Periodicidad no admitida (RF-16) | «No creé nada: esa periodicidad no la manejo. Puedo hacer recurrentes cada 1 a 365 días, cada 1 a 52 semanas, ciertos días de la semana (también cada 2 o más semanas) o un día del mes cada 1 a 12 meses. Por ejemplo: «cada lunes sacar la basura».» (fecha límite: «…la fecha límite puede ser de 0 a 30 días después de aparecer.») |
| Dos veces por semana (RF-64) | «¿Qué días de la semana? Por ejemplo: «martes y viernes».» |
| Cancelar, Telegram | ««X» es recurrente (🔁 cada 5 días). ¿La cancelo solo esta vez o para siempre?» [Solo esta vez] [Para siempre] |
| Cancelar, texto y voz | «¿Solo esta vez o para siempre?» |
| Solo esta vez | «🗑 Cancelada solo esta vez: X. Vuelve el jue 12 nov.» / «…Vuelve en 5 días.» |
| Para siempre | «🗑 Cancelada: X. La serie terminó: no vuelve más.» |
| Editar, Telegram | «Cambié esta tarea. ¿Solo esta vez o también las próximas?» [Solo esta vez] [También las próximas] |
| Editar, texto y voz | «¿Solo esta vez o también las próximas?» |
| También las próximas | «Listo: las próximas también saldrán así.» |
| Sin respuesta o respuesta que no lo es | «No cancelé nada.» / «El cambio quedó solo en esta tarea.» / «No creé la recurrente.» |
| Botón tardío (RF-67) | «Esa tarea ya cambió» |
| Mensaje de RF-55 | «🔁 Hoy te tocan:\n• Regar las plantas · 🔁 cada 5 días» |
| Insistir | «🔔 Sigue pendiente: …\nTe insisto cada 30 min hasta que lo marques como hecho.»; ayuda «/insistir 3 30: te insisto con el aviso de la tarea 3 cada 30 min hasta que esté hecha (0 lo detiene)»; uso «Uso: /insistir 3 30 (tarea 3, cada 30 minutos). Con 0 dejo de insistir.»; «No sé en qué tarea dejar de insistir. Usa /insistir con su número y 0.» |
| Hábitos | «🌱 Hábito creado: …», «🌱 Hábito de hoy: …» |
| Ayuda | Línea nueva: «cada lunes sacar la basura»: una tarea recurrente; las ves y cambias en la página, Tareas → Recurrentes. |

## 7. Estrategia de tests

Comando: `~/.hermes/venv/Scripts/python.exe -m unittest discover -s tests` (con
`-W error::SyntaxWarning`, según CLAUDE.md). SQLite en memoria, modelo falso (el `FakeLLM` de los
tests de hoy), reloj inyectado y sin red (constitución, 4). Las tareas de lógica van con los tests
primero (en rojo).

- **`tests/test_recurrence.py` (pura):**
  - Cada tipo en los modos que admite, también días de la semana cada N.
  - Modo por defecto y modo forzado a fecha fija.
  - Primera copia de cada tipo (lunes dicho en lunes o en martes; «martes por medio» dicho un viernes;
    «cada 3 meses» el 31 de enero, con la siguiente el 30 de abril).
  - Días 29 a 31 y febrero bisiesto.
  - `aparicion_pendiente` con varias fechas pasadas (la más reciente en fecha fija; la que tocaba en
    desde que se completa).
  - `tras_cerrar` en los dos modos (también cerrar en una fecha de la serie).
  - `al_reanudar` con y sin copia activa.
  - `al_editar`, también sin copias y con la fecha recalculada ya pasada (RF-70).
  - Límites (1/365, 1/52, 1/12, día 1/31, fecha límite 0/30 y sus valores fuera de rango).
  - Equivalencias de RF-63, «dos veces por semana» y minutos u horas (None).
  - `answer_kind` y `days_answer`.
  - `rule_from_form` (obligatorios, valores por defecto y el `field` de cada error).
  - `interval_text`, `state_text`, `instantes` (sin hora, vence a las 23:59) e `inicio_insistir`.
- **`tests/test_recurring.py` (integración):**
  - Crear por frase (Telegram, página con categoría de tarjeta, voz) y con el formulario.
  - Primera copia y sin mensaje aparte.
  - Aparición a medianoche y con «No me molestes».
  - Hermes apagado varios días (una copia con la fecha en que tocaba, en «Atrasadas»).
  - Copia con fecha pasada; posponer.
  - Completar con pasos pendientes y por el último paso; reabrir un paso.
  - Cancelar solo esta vez (dos modos) y para siempre (copia cancelada y serie eliminada).
  - `copy_cancel` (cancela, no borra) y `_delete` rechazado.
  - Cancelar todas las pendientes.
  - Botones tardíos («Esa tarea ya cambió»).
  - Borrar la serie (plantilla eliminada y copia desvinculada); copias en Terminadas sin 🔁.
  - Deshacer en la copia más reciente y en una anterior.
  - Pausar y reanudar con y sin copia activa.
  - Cambiar intervalo o modo (también sin copias).
  - Interruptor (no crea series ni copias, no pregunta, completar y cancelar cuentan; al encender
    recalcula).
  - Avisos con y sin hora (RF-56, sin ⏰ en `all_day`).
  - Insistir en una copia sin hora (a la hora del resumen, desde que aparece si es más tarde, con «No
    insistir entre»).
  - RF-55 (un mensaje, ninguno sin copias, a la hora de RF-62).
  - Preguntas sin botones: plazo de 2 minutos, respuesta en otro canal, frase que no es respuesta (nota
    + orden normal).
  - Pasos de una copia sin pregunta y edición «Solo esta vez / También las próximas».
  - Marcas en `format_task`, resumen, cierre, revisión, Planear mi día y «¿Qué sabes de…?».
- **Existentes que se ajustan o amplían:**
  - `test_core` («/insistir», alias «/repetir», frases de RF-5, 🔔, resumen apagado y su hora).
  - `test_spoken` (texto de Insistir).
  - `test_v2` (🌱 y las tareas con Insistir de antes siguen insistiendo).
  - `test_settings` (`time_off`, «No insistir entre» con el mismo valor, interruptor `live`).
  - `test_taskedit` (acciones `series_*`, `scope`, `due_day`, `question_expired`).
  - `test_status` (`act` con `field`, datos de `recurring`).
  - `test_homevoice` (escucha de 120 s sin palabra de activación y el texto de vencimiento).
  - `test_pagevoice` (`awaits`).
  - `test_bills`, `test_dayplan`, `test_followup` (resumen apagado: siguen a la hora de RF-62, RF-69).
  - `test_search_links` (marca).
  - `test_page_texts` (`RENAMES` y `TEXTOS_SPEC_003`).
  - `test_design_tokens` (el CSS nuevo solo usa tokens).
- **Migración (RNF-3):** test que abre una base con el esquema de hoy (tareas, pasos, `repeat_minutes`,
  hábitos y pagos), la migra y comprueba que todo sigue igual y que una tarea con Insistir sigue
  avisando.
- **Modelo real (RNF-5):** `evals/eval_intents.py` con `ROUTE_CASES`. Se ejecuta a mano y no entra en
  la suite.
- **Interfaz (RNF-6, CLAUDE.md «Verificación»):** Playwright en la demo (`tests/browser/demo_server.py`)
  y en http://127.0.0.1:47822: 375×812 y 1280×800, claro y oscuro, teclado (Tab, Enter, Espacio,
  Escape), consola y peticiones fallidas. Checkpoint visual en la primera tarea que construya la
  sección. En el Hermes real, solo textos neutros con «SPEC003» y sin verbos de acción; después se
  borra desde la página, primero las series y luego las copias ya desvinculadas (RNF-7, MEMORY.md).

## 8. Decisiones (con la alternativa descartada)

1. **Dos módulos: `recurrence.py` (puro) y `recurring.py` (E/S).** *Descartado:* uno solo, como
   `bills.py`. Las fechas y las frases tienen muchos casos (RNF-4) y así se prueban sin base ni reloj.
2. **Plantilla en una tabla `series` con los pasos en JSON.** *Descartado:* una tabla `series_steps`.
   Son como mucho 15 títulos sin estado propio, se leen y se escriben siempre juntos y borrar la serie
   es un solo `DELETE`.
3. **La copia es una tarea con `series_id` y `all_day`.** *Descartado:* una tabla de copias aparte.
   Todas las vistas, avisos, pasos y Terminadas funcionan sin cambios (RF-48 «como cualquier tarea»).
4. **Copia con solo el día = `due_at` a las 00:00 con `all_day = 1`.** Vencida desde el final de su
   día y sin ⏰. *Descartado:* `due_at = NULL`. Perdería su fecha en el resumen, el calendario y
   «Atrasadas».
5. **Estado de la serie con `next_on` y la copia activa consultada en `tasks`.** *Descartado:* guardar
   todas las fechas futuras. Habría que recalcularlas en cada edición, pausa o cambio del interruptor.
6. **La periodicidad la lee el código (expresiones regulares en `recurrence.parse`); el título, la
   categoría, la hora y los pasos, el modelo.** *Descartado:* un intent `create_series` con campos
   nuevos en el esquema. El modelo local se equivoca con los números y los límites (RF-16, RF-12)
   tienen que ser deterministas; así se sigue el patrón de `repeat_in_text`. Todo es local (RNF-1).
7. **Ganchos genéricos en `Assistant`, conectados en `__main__.py`** (regla de CLAUDE.md).
   *Descartado:* meter la lógica de series en `assistant.py`.
8. **Acciones y datos de la página por `/tasks`.** *Descartado:* una ruta `/series` nueva. Habría que
   tocar las listas de rutas permitidas de `status.py` (zona de seguridad, RNF-2), y la sección vive
   en la vista Tareas, que ya refresca `/tasks` cada 5 s.
9. **Canal de la orden como `ContextVar` y argumento de `handle_text`.** *Descartado:* deducirlo de
   `spoken`. Las notas de voz de Telegram también son voz y RF-33 les da botones.
10. **Una sola pregunta sin botones pendiente, en `kv`, con canal y vencimiento.** *Descartado:* tenerla
    en memoria. Se perdería al reiniciar y no la verían los tests de integración.
11. **Aparición de copias en `always_ticks`, antes del corte de «No me molestes»** (RF-68), y los
    mensajes en `extra_ticks`, después. *Descartado:* sacar el corte de `tick`, que cambiaría todos los
    avisos.
12. **Resumen: `time_off` y la última hora en `kv['summary_last_time']`, guardada por el scheduler
    mientras el resumen está encendido.** *Descartado:* un interruptor aparte más la hora (RF-60 pide
    apagarlo «de la misma forma» que el Cierre del día) y guardar la hora en el `.env` (la privacidad de
    la spec la sitúa en la base de Hermes).
13. **Insistir sin renombrar datos** (`repeat_minutes`, `HERMES_REPEAT_QUIET`, botones y claves
    internas). *Descartado:* renombrarlos. Exigiría migrar datos y `.env` sin ganancia para el usuario
    (RF-7, propuesta del usuario).
14. **Sección Recurrentes debajo de las tarjetas** (apartado 6.3). *Descartado:* tercer modo junto a
    Lista/Calendario.
15. **`act()` devuelve `field`** cuando el error lo trae (RF-59). *Descartado:* repetir toda la
    validación en el navegador. La validación del servidor manda y la del navegador solo adelanta.

## 9. Decisiones del usuario sobre las preguntas del plan

Preguntas abiertas: ninguna. Las cuatro que surgieron al redactar el plan las decidió el usuario con la
opción recomendada y están guardadas en la spec (sin cambiar su Estado) y en `clarify.md` («Preguntas
resueltas en la fase de plan»).

- **P1 → RF-69.** Con el resumen apagado, «Planear mi día», «Correos que esperan respuesta» y los
  avisos de Pagos se siguen mandando a la hora del resumen de RF-62, como si se hubiera enviado.
  *Descartado:* callarlos o darles una hora fija propia (cambiaría funciones que tienen su propio
  interruptor). En el plan: `_send_summary_if_needed` marca `SUMMARY_KEY` aunque no envíe y `bills.py`
  recibe la hora efectiva (5.5, 2.2).
- **P2 → RF-70 (y RF-57, definición «Aparecer»).** Si al cambiar el intervalo o el modo la fecha
  recalculada ya pasó, la copia aparece al guardar con fecha de hoy, sin salir en «Atrasadas».
  *Descartado:* la fecha recalculada (saldría atrasada) o la siguiente fecha futura (dejaría la serie
  sin copia hasta entonces). En el plan: `al_editar` (4.2) y la aparición tras `series_update`.
- **P3 → RF-58 ajustado.** Con la categoría vacía en el formulario, la serie queda en «personal», como
  una tarea hoy. *Descartado:* una categoría vacía nueva con un grupo «Sin categoría». En el plan:
  `rule_from_form` (4.5).
- **P4 → RF-71 (y RF-57).** Una copia con hora de aviso que aparece por una acción del usuario (crear,
  reanudar o cambiar el intervalo o el modo) cuando esa hora ya pasó no manda el ⏰. *Descartado:*
  mandarlo enseguida como atrasado. En el plan: `appear` marca `notified_at` (5.3).

## 10. Constitución y CLAUDE.md

- **1. Stack mínimo:** solo biblioteca estándar, SQLite y Ollama. Sin dependencias nuevas.
- **2. La spec manda:** cada parte cita su RF. Lo que la spec no cubría (P1 a P4) ya está en la spec
  como RF-69 a RF-71 y RF-58 ajustado (apartado 9).
- **3. Lógica separada:** las funciones nuevas viven en `recurrence.py` y `recurring.py` y guardan con
  `store.py`. `status.py` y `telegram.py` solo presentan y llaman. Tiene su interruptor en Ajustes →
  Funciones.
- **4. Tests:** los de los apartados 7 y RNF-4, sin red ni datos reales. La interfaz, con Playwright en
  47822.
- **5. Datos:** nada sale de la laptop (RNF-1). Sin secretos ni cambios en Gmail o Calendar. La página
  sigue en 127.0.0.1 y las protecciones de POST no cambian (RNF-2).
- **6. Idioma:** textos en español e identificadores en inglés.

No se ha detectado ninguna violación. Límites de CLAUDE.md que aplican: crear 4 archivos nuevos y
cambiar el formato de los datos guardados exigen la aprobación del usuario. El cambio de formato está
aprobado en principio (RNF-3) y la migración se detalla en el apartado 3. No hay descargas ni
instalaciones.

## 11. Cobertura de RF

| RF | Dónde |
|---|---|
| RF-1 a RF-7 | `assistant.py`, `spoken.py`, `settings.py`, `scheduler.py`, `status.py` (6.8, 6.9); datos sin renombrar (3) |
| RF-8 a RF-17, RF-63, RF-64 | `recurrence.parse`/`primera_aparicion` (4.2, 4.5), `create_hook` (5.2), `llm.py`, `scope_category` |
| RF-18 a RF-28 | `recurrence` (4.1 a 4.3), `appear_tick`/`appear`/`on_closed` (5.3, 5.4), `store.py` |
| RF-29 | `on_reopened` (5.4), `taskedit._reopen` |
| RF-30 a RF-32, RF-55 a RF-57, RF-71 | `due_unnotified`, `format_task`/`task_mark`, `message_tick` (5.5), `appear` (5.3) |
| RF-33 a RF-37, RF-65 a RF-67 | `cancel_guard`, `cancel_once`/`cancel_forever`, `answer_hook`, botones, `copy_cancel`, `homevoice`, `bulk cancel` (5.4) |
| RF-38 a RF-41 | `edit_hook`, `TaskEditor._edit` con `scope` y `due_day`, editor de la página (5.4, 6) |
| RF-42 a RF-47, RF-58, RF-59, RF-70 | `Recurring.snapshot`/`apply`, `al_editar` (4.2), `rule_from_form`, sección y formulario (5.6, 6) |
| RF-48 | `task_mark`, `search.py`, `dayplan.py`, marcas de la página (6.4) |
| RF-49, RF-50 | `settings.py`, `config.py`, interruptor en todos los puntos de 5.5 |
| RF-51 | `extras.py`, `scheduler.py` |
| RF-52 a RF-54 | Apartado 6.7 y verificación (7) |
| RF-60 a RF-62, RF-69 | `config.py`, `settings.py`, `scheduler._send_summary_if_needed`, `summary_hour` (5.5), `bills.py` (`after`) |
| RF-68 | `always_ticks` (5.3) |
| RNF-1 a RNF-9 | 4.5 (local), 5.6/8.8 (seguridad), 3 (migración), 7 (tests, eval y verificación), 6 (diseño previo), 6.8 (textos) |

Estimación para tasks.md: unas 26 tareas en 3 lotes (A: Insistir, hábitos y resumen apagable; B:
lógica, datos y ciclo de vida; C: página, voz, eval, demo y verificación). Son menos de 30, así que no
hace falta dividir la spec.
