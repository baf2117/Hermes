# Tareas — Spec 003: Tareas recurrentes (y «repetir» pasa a «Insistir»)

Parte de `plan.md` (aprobado por el usuario, con los 4 archivos nuevos y el cambio de formato de
los datos) y de `spec.md` (Estado: aprobada; P1 a P4 recogidas como RF-69, RF-70, RF-71 y RF-58).

## Reglas comunes
- **Comando de tests** (de `CLAUDE.md`, desde la raíz y sin `cd`):
  `~/.hermes/venv/Scripts/python.exe -m unittest discover -s tests`, también con
  `-W error::SyntaxWarning`. RNF-9 (todo en verde) aplica a todas las tareas.
- **Lógica:** tests primero (en rojo), después el código y el comando de tests en verde. SQLite en
  memoria, modelo falso, reloj inyectado y sin red (plan, apartado 7).
- **Archivos nuevos aprobados:** `hermes/recurrence.py`, `hermes/recurring.py`,
  `tests/test_recurrence.py` y `tests/test_recurring.py`. Ningún otro archivo nuevo ni dependencia
  nueva. El único cambio de formato de los datos es el del apartado 3 del plan (tabla `series`,
  columnas `tasks.series_id` y `tasks.all_day`), sin renombrar ni borrar nada.
- **Seguridad sin cambios (RNF-2):** ninguna tarea toca Host, Origin, token, sesiones ni la lista de
  rutas permitidas de `status.py`; las acciones nuevas van por `/tasks`.
- **Identificadores en inglés** aunque el pseudocódigo del plan esté en español (`MEMORY.md`).
- **Verificación de interfaz [P2]:** con la demo de datos ficticios `tests/browser/demo_server.py`
  (puerto 47823; 47825 si hace falta un segundo servidor), sin parar el Hermes real, con el MCP de
  Playwright (consola y peticiones fallidas sin errores) y `tests/browser/medir.js`. Parar la demo
  con `--parar-con` (no con taskkill) y borrar sus carpetas temporales.
- **Hermes real (http://127.0.0.1:47822, RNF-7):** reinicio con `schtasks /End /TN "Hermes"`
  (en Git Bash con `MSYS_NO_PATHCONV=1`), esperar a que 47822 quede libre y
  `schtasks /Run /TN "Hermes"`. Solo textos neutros con la marca «SPEC003» y **sin verbos de acción**
  (nada de borrar, cancelar, completar…). Lo creado se borra desde la página: primero las series desde
  Recurrentes y después, con su botón de borrar, las copias ya desvinculadas. Se informa solo de
  cantidades, nunca del contenido de datos reales.
- **Checkpoint visual:** capturas en `specs/003-tareas-recurrentes/checkpoint/Tn-<ancho>-<claro|oscuro>.png`
  (no se versionan); sin el sí del usuario no empieza la siguiente tarea de interfaz.
- **Textos visibles:** los de los apartados 6.8 y 6.9 del plan; los de la página van en
  `TEXTOS_SPEC_003` y los retirados de Insistir en `RENAMES` (`tests/test_page_texts.py`).
- **Entre los lotes C y D** la página ya recibe las copias, pero todavía no tiene la sección
  Recurrentes, las marcas ni el diálogo de elección (el botón de borrar de una copia activa responde
  «Esa tarea ya cambió. Recarga la página.»). Es un estado intermedio de la rama de la spec.

## Lote A — Insistir, hábitos y resumen apagable

- [x] **T1. Insistir en Telegram y voz: 🔔 y textos de Insistir en `assistant.py`, `spoken.py` y el aviso de `scheduler.py`; comando «/insistir» con «/repetir» como alias; frases de hoy más «insísteme cada 30 min» y «deja de insistir»; sin renombrar `repeat_minutes` ni `HERMES_REPEAT_QUIET` (tests primero).** RF-1, RF-2, RF-3, RF-4, RF-5, RF-7
 - Depende de: ninguna
 - Toca: hermes/assistant.py, hermes/spoken.py, hermes/scheduler.py, tests/test_core.py, tests/test_spoken.py, tests/test_v2.py
 - Paralelo: sí
 - Hecho cuando: los tests nuevos se han visto en rojo y pasan: «/insistir 3 30» y «/repetir 3 30» hacen lo mismo (y 0 deja de insistir); la ayuda muestra «/insistir» y no «/repetir»; «repítemelo cada 30 min», «recuérdamelo cada hora hasta que lo haga», «insísteme cada 30 min», «deja de repetir», «no me lo repitas» y «deja de insistir» se atienden como hoy; los textos de Insistir de la tabla 6.9 del plan (aviso con 🔔, uso, ayuda y «No sé en qué tarea dejar de insistir…») están en Telegram y en voz, y ninguno dice «repetir», «repito», «repite» ni «se repite» ni usa 🔁; el aviso normal sigue con ⏰; una tarea con `repeat_minutes` guardada antes sigue insistiendo con su intervalo y respeta `HERMES_REPEAT_QUIET`; el comando de tests está en verde.

- [x] **T2. Hábitos con 🌱: «🌱 Hábito creado: …» en `extras.py` y «🌱 Hábito de hoy: …» en `scheduler.py` (tests primero).** RF-51
 - Depende de: T1
 - Toca: hermes/extras.py, hermes/scheduler.py, tests/test_v2.py
 - Paralelo: sí
 - Hecho cuando: los tests se han visto en rojo y pasan: crear un hábito responde «🌱 Hábito creado: …» y el mensaje del hábito del día usa 🌱; ningún texto de hábitos usa 🔁; rachas y «hecho hoy» funcionan igual; el comando de tests está en verde.

- [x] **T3. Ajustes: «Resumen de la mañana» pasa a `time_off` («Vacío para apagarlo.») con `summary_enabled` en `config.py` y en `LIVE_FIELDS`; «No repetir avisos entre» pasa a «No insistir entre» con su ayuda «Insistir descansa en este horario.» y la misma clave y valor (tests primero).** RF-6, RF-60
 - Depende de: ninguna
 - Toca: hermes/config.py (compartido), hermes/settings.py (compartido), tests/test_settings.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: sin la variable, o con `HERMES_SUMMARY_TIME=07:30`, el resumen está encendido a las 07:30; con la variable vacía u `off`, `summary_enabled` es `False` y `summary_time` toma la hora por defecto; el cambio se aplica sin reiniciar (`live`); «No insistir entre» lee y guarda `HERMES_REPEAT_QUIET` con el valor de antes; el comando de tests está en verde.

- [x] **T4. Resumen apagable en el scheduler: no se envía apagado (tampoco tarde), `summary_hour(config, store)` con la última hora en `kv['summary_last_time']` o 07:30, `SUMMARY_KEY` marcado aunque no se envíe, y `bills.py` con la hora efectiva (`after` inyectado y conectado en `__main__.py`) (tests primero).** RF-60, RF-61, RF-62, RF-69
 - Depende de: T2, T3
 - Toca: hermes/scheduler.py, hermes/bills.py, hermes/__main__.py (compartido), tests/test_core.py, tests/test_bills.py, tests/test_dayplan.py, tests/test_followup.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: encendido, el resumen sale a su hora como hoy (también tarde al arrancar) y se guarda `summary_last_time`; apagado, no sale ni tarde, y la hora efectiva es la última configurada o 07:30 si nunca hubo una; al volver a encenderlo con una hora sale a esa hora; con el resumen apagado, «Planear mi día», «Correos que esperan respuesta» y los avisos de Pagos salen a partir de la hora efectiva y se callan solo con su propio interruptor; `bills.py` sigue sin abrir la base por su cuenta; el comando de tests está en verde.

- [x] **T5. Página: textos e icono de Insistir (selector «No insistir» / «Insistir cada 15 min»…, 🔔 en tarjetas, editor y Terminadas, sin 🔁 para Insistir), «No insistir entre» y el ajuste del resumen apagable en Ajustes, y 🌱 donde la página muestre hábitos con 🔁; `RENAMES` y `TEXTOS_SPEC_003` en `tests/test_page_texts.py`.** RF-1, RF-2, RF-6, RF-51, RF-54, RF-60
 - Depende de: T1, T3, T4
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde, con los textos retirados del apartado 6.8 del plan en `RENAMES` (ninguno sigue en la página) y los nuevos en `TEXTOS_SPEC_003`; verificación [P2] con la demo: el selector del editor ofrece «No insistir» y «Insistir cada …», las tareas con Insistir muestran «🔔 cada 30 min» en la tarjeta y en Terminadas, el ⏰ del aviso no cambia, Ajustes muestra «No insistir entre» con su valor y el resumen se apaga dejándolo vacío; a 375×812 y 1280×800, en claro y en oscuro, sin desplazamiento horizontal y con consola y peticiones sin errores; en 47822, tras reiniciar Hermes, se comprueban solo esos textos y que las tareas que ya insistían muestran 🔔 (sin crear ni cambiar datos), informando solo cantidades.

## Lote B — Lógica pura, datos y ganchos

- [x] **T6. `hermes/recurrence.py`, fechas y ciclo de vida (puro, sin base ni reloj): `Rule`, `LIMITS`, `DEADLINE_DAYS`, fecha de la serie, `siguiente`, `ultima_entre`, primera aparición, tras cerrar, aparición pendiente, al reanudar, al editar (con RF-70), próxima, instantes de una copia (sin hora y vencimiento a las 23:59) e inicio de Insistir (tests primero).** RF-17, RF-19, RF-20, RF-21, RF-22, RF-23, RF-27, RF-28, RF-32, RF-34, RF-43, RF-45, RF-70
 - Depende de: ninguna
 - Toca: hermes/recurrence.py, tests/test_recurrence.py
 - Paralelo: sí
 - Hecho cuando: los tests de `tests/test_recurrence.py` del apartado 7 del plan se han visto en rojo y pasan: cada tipo en los modos que admite (también días de la semana cada N); primera copia de cada tipo («cada lunes» dicho en lunes y en martes, «martes por medio» dicho un viernes, «cada 3 meses» el 31 de enero con la siguiente el 30 de abril); días 29 a 31 y febrero bisiesto; aparición pendiente con varias fechas pasadas (la más reciente en fecha fija, la que tocaba en desde que se completa); tras cerrar en los dos modos (también en una fecha de la serie); al reanudar con y sin copia activa; al editar sin copias, con copia activa y con la fecha recalculada ya pasada (hoy); instantes con y sin hora y fecha límite 0; inicio de Insistir a la hora del resumen o desde la creación si es más tarde; el módulo no importa `store`, red ni reloj; el comando de tests está en verde.

- [x] **T7. `hermes/recurrence.py`, textos y frases: intervalo legible, modo y estado de la fila, día corto, `parse` (periodicidades, equivalencias de RF-63, modo por defecto y forzado, fecha límite relativa, límites, «dos veces por semana» y solo minutos u horas), `answer_kind`, `days_answer` y `rule_from_form` con `FormError(field)` (tests primero).** RF-8, RF-9, RF-10, RF-11, RF-12, RF-16, RF-42, RF-58, RF-59, RF-63, RF-64, RF-65
 - Depende de: T6
 - Toca: hermes/recurrence.py, tests/test_recurrence.py
 - Paralelo: sí
 - Hecho cuando: los tests se han visto en rojo y pasan: `interval_text` da los ejemplos del apartado 4.4 del plan; `state_text` da «En pausa», «Vuelve el …», «Activa desde … · vuelve el …» y «… vuelve 5 días después de completarla» (o «N semanas»); `parse` reconoce los cuatro tipos y las equivalencias de RF-63, pone «desde que se completa» por defecto en días y semanas y fecha fija siempre en días de la semana y día del mes, lee «vence N días después» y «vence el mismo día», devuelve `RuleProblem` con el texto de la tabla 6.9 para «cada 400 días», «cada 0 días», «cada 60 semanas», «cada 13 meses», «el 35 de cada mes» y «vence 31 días después», acepta 365 días, 52 semanas y 12 meses, devuelve `AskDays` con «dos veces por semana» sin días y `None` con solo minutos u horas; `answer_kind` y `days_answer` reconocen las frases del apartado 4.5 y dan `None` con cualquier otra; `rule_from_form` exige título, intervalo y al menos un día, aplica los límites, pone «personal» y «media» por defecto, solo admite «desde que se completa» en días y semanas y cada error trae su `field`; el comando de tests está en verde.

- [x] **T8. `store.py`: migración compatible (tabla `series`, columnas `tasks.series_id` y `tasks.all_day`), campos nuevos de `Task` y `overdue_from` al final del día en las copias con solo el día, `due_unnotified` sin `all_day`, `update_task` con `series_id` y `all_day` (cambiar `due_at` sin `all_day` lo pone a 0), CRUD de series (`delete_series` desvincula las copias en una transacción) y `scope_category()` (tests primero).** RF-14, RF-18, RF-19, RF-25, RF-26, RF-30, RF-35, RF-40, RF-46
 - Depende de: ninguna
 - Toca: hermes/store.py (compartido), tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: los tests de `tests/test_recurring.py` se han visto en rojo y pasan: una base con el esquema de hoy (tareas, pasos, `repeat_minutes`, hábitos y pagos) se migra al abrirla sin perder nada y una tarea con Insistir sigue avisando (RNF-3); abrirla dos veces no falla; una tarea `all_day` no sale en `due_unnotified` ni está vencida hasta el final de su día; posponerla deja `all_day = 0`; `add_series`, `get_series`, `series_list` y `update_series` guardan y leen todos los campos del apartado 3 del plan (pasos en JSON); `delete_series` elimina la serie y deja sus copias con `series_id` NULL; `scope_category()` devuelve la categoría del ámbito `new_tasks` en curso o `None`; no se renombra ni se borra ninguna tabla o columna; el comando de tests está en verde.

- [x] **T9. Interruptor «Tareas recurrentes» en Ajustes → Funciones: `recurring_enabled` (`HERMES_RECURRING`) en `config.py`, encendido por defecto y `live` en `settings.py` (tests primero).** RF-49
 - Depende de: T3
 - Toca: hermes/config.py (compartido), hermes/settings.py (compartido), tests/test_settings.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: sin la variable el interruptor está encendido; apagarlo y encenderlo desde Ajustes cambia `recurring_enabled` sin reiniciar (`LIVE_FIELDS`); el interruptor aparece en Funciones con el texto «Tareas recurrentes»; el comando de tests está en verde.

- [x] **T10. Ganchos genéricos en `assistant.py`: `answer_hooks`, `create_hooks`, `cancel_guards` (con `guarded=False`), `finish_hooks` (en `_finish`, también al completarse por el último paso, y en `_confirm_bulk_cancel`), `edit_hooks` y `task_mark` en `format_task` y `reminder_text`; canal de la orden (`ContextVar`, argumento `channel` de `handle_text`); `Reply.awaits_answer`; `format_due` y `format_when` sin hora para `all_day` (tests primero).** RF-24, RF-31, RF-36, RF-39, RF-48, RF-56, RF-65, RF-66
 - Depende de: T1, T4, T8
 - Toca: hermes/assistant.py, tests/test_core.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan con ganchos falsos: sin ganchos registrados todo responde como antes (la suite existente sigue en verde); `answer_hooks` corre antes de comandos y ganchos de texto, y un `str` se antepone a la respuesta de la orden normal; `create_hooks` puede sustituir la creación; `cancel_guards` puede frenar una cancelación y `guarded=False` la salta; `finish_hooks` recibe el cierre de la principal al completarla con pasos pendientes, al completar su último paso y al cancelar todas las pendientes; `edit_hooks` recibe los cambios tras guardarlos; `task_mark` se añade en `format_task` y en `reminder_text`; `handle_text` acepta `channel` (por defecto `telegram`) y el gancho lo ve; una tarea `all_day` se muestra con solo el día («Hoy», «Mañana», «jue 12 nov»); el comando de tests está en verde.

## Lote C — Ciclo de vida, preguntas y conexión

- [x] **T11. `hermes/recurring.py`, núcleo: clase `Recurring` con `create_hook` (frase con periodicidad, `AskDays`, `RuleProblem`, categoría de la tarjeta, Insistir de la frase), `appear` (copia con pasos, `series_id`, `all_day`, fecha límite y RF-71), `on_closed`, `on_reopened`, `task_mark` y el interruptor apagado en esos puntos; instrucción y ejemplos de periodicidad en el prompt de `llm.py` (tests primero).** RF-8, RF-10, RF-11, RF-12, RF-13, RF-14, RF-16, RF-17, RF-18, RF-19, RF-22, RF-23, RF-24, RF-25, RF-26, RF-29, RF-34, RF-48, RF-50, RF-57, RF-63, RF-64, RF-71
 - Depende de: T7, T8, T9, T10
 - Toca: hermes/recurring.py, hermes/llm.py, tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: los tests de integración (SQLite en memoria, modelo falso, reloj fijo) se han visto en rojo y pasan: «cada 5 días regar las plantas» crea la serie y la primera copia hoy, con la respuesta de la tabla 6.9 y sin mensaje aparte; «cada lunes …» dicho un martes no crea copia hasta el lunes; los pasos, la hora, la fecha límite relativa y el Insistir de la frase pasan a la plantilla y a la copia; «todos los días a las 8 … y repítemelo cada 30 minutos» crea la serie con Insistir; «cada hora …» y «cada 30 minutos …» siguen siendo Insistir; «nuevo hábito: …» y «pagué la luz 345» siguen como hoy; lo que está fuera de límites no crea ni serie ni tarea; «dos veces por semana» pregunta los días con `awaits_answer`; desde el ámbito de una tarjeta la plantilla queda en esa categoría; una serie «cada día a las 9» creada a las 18:00 no manda el ⏰ y una «a las 20:00» sí; completar (también por el último paso) y cancelar calculan `next_on` en los dos modos; reabrir la copia más reciente la deja activa y anula la siguiente, y reabrir una anterior o de una serie borrada la desvincula; nunca hay dos copias activas; con el interruptor apagado no se crea ninguna serie, no hay marca y cerrar sigue contando; el prompt de `llm.py` no añade campos al esquema; el comando de tests está en verde.

- [x] **T12. Aparición programada y mensajes: `always_ticks` en `scheduler.py` antes del corte de «No me molestes»; `appear_tick` (Hermes apagado, copia activa, interruptor reencendido) y `message_tick` en `extra_ticks` (mensaje de RF-55 con el resumen apagado e Insistir de las copias sin hora desde la hora del resumen o desde que aparecen) (tests primero).** RF-20, RF-21, RF-27, RF-30, RF-31, RF-32, RF-45, RF-50, RF-55, RF-56, RF-62, RF-68
 - Depende de: T11, T4
 - Toca: hermes/scheduler.py, hermes/recurring.py, tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: a medianoche aparecen las copias que tocan sin ningún mensaje, también con «No me molestes»; con Hermes apagado tres lunes sale una sola copia con la fecha del último lunes, en «Atrasadas»; con copia activa no se crea otra; con el interruptor apagado no aparece nada y al encenderlo se recalcula según RF-45; una copia sin hora no manda ⏰ y una con hora manda su aviso con 🔁 y el intervalo; el resumen encendido incluye las copias del día con 🔁 y su intervalo y las pasadas en «Atrasadas»; con el resumen apagado sale un solo mensaje «🔁 Hoy te tocan:» a la hora de RF-62, ninguno sin copias y ninguno con el interruptor apagado; Insistir de una copia sin hora empieza a la hora del resumen, o desde que aparece si es más tarde, y respeta «No insistir entre»; los demás avisos del scheduler no cambian; el comando de tests está en verde.

- [x] **T13. Cancelar y editar la copia activa: `cancel_guard` (botones en Telegram, pregunta en texto o voz en página y casa), `cancel_once` y `cancel_forever` (también «Esa tarea ya cambió»), botones `rcancel1`, `rcancelall`, `redit1` y `reditall`, `edit_hook` y `forward_changes`, `answer_hook` con plazo de 120 s y canal, respuesta de días de RF-64 y `expire_question` (tests primero).** RF-33, RF-34, RF-35, RF-36, RF-37, RF-39, RF-41, RF-64, RF-65, RF-66, RF-67
 - Depende de: T12
 - Toca: hermes/recurring.py, tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: cancelar una copia activa por Telegram pregunta con «Solo esta vez» y «Para siempre» y no cancela nada sin respuesta; en la página y en casa pregunta «¿Solo esta vez o para siempre?» con `awaits_answer`; «Solo esta vez» cancela la copia (con sus pasos) y la serie sigue en los dos modos; «Para siempre» cancela la copia y elimina la serie, con la respuesta de la tabla 6.9; un botón o una respuesta tardíos (copia cerrada, ya no activa, desvinculada, serie en pausa o borrada) responden «Esa tarea ya cambió» sin hacer nada; cancelar todas las pendientes cancela las copias como «Solo esta vez» sin preguntar; cambiar el título, la categoría, la urgencia o Insistir de la copia pregunta «Solo esta vez / También las próximas» y «También las próximas» pasa el cambio a la plantilla sin tocar pasos ni fechas; los pasos de una copia (añadir, quitar, renombrar, cancelar, completar) no preguntan ni cambian la plantilla; la respuesta del mismo canal en 2 minutos cuenta, la de otro canal no, sin respuesta se dice «No cancelé nada.», «El cambio quedó solo en esta tarea.» o «No creé la recurrente.», y una frase que no es respuesta da esa nota y se atiende como orden normal; «martes y viernes» como respuesta crea la serie de RF-64; el comando de tests está en verde.

- [x] **T14. Datos y acciones de la página en `Recurring`: `snapshot()` (`recurring: {enabled, series}` con textos y `next_sort`) y `apply` para `series_create`, `series_update` (al editar, con RF-70 y RF-71), `series_pause`, `series_resume`, `series_delete`, `copy_cancel` y `question_expired` (tests primero).** RF-15, RF-33, RF-35, RF-42, RF-43, RF-44, RF-45, RF-46, RF-47, RF-57, RF-58, RF-59, RF-70, RF-71
 - Depende de: T13
 - Toca: hermes/recurring.py, tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: `snapshot()` trae cada serie con los campos del apartado 5.6 del plan, ordenadas (en curso por próxima aparición, después las pausadas y por título) y `enabled`; `series_create` crea la serie y su primera copia según RF-17 y devuelve `FormError` con `field` ante datos inválidos (sin guardar nada); `series_update` guarda la plantilla sin tocar la copia activa ni Terminadas, recalcula con un cambio de intervalo o modo (también sin copias) y, si la fecha recalculada ya pasó, hace aparecer la copia con fecha de hoy y sin ⏰ si su hora pasó; pausar no crea copias y deja la activa; reanudar no crea copias por las fechas pasadas; borrar elimina la serie y deja la copia activa pendiente y desvinculada; `copy_cancel` con `once` o `forever` cancela (nunca borra) y, con el interruptor apagado, cancela como «Solo esta vez»; `question_expired` solo contesta si la pregunta sigue pendiente; el comando de tests está en verde.

- [x] **T15. `taskedit.py` y `act()` de `status.py`: canal `page` y `awaits` en `_say`; `scope` (`once`/`forward`), `due_day` y la comprobación de «Esa tarea ya cambió» en `_edit`; `_delete` rechaza una copia activa; `_reopen` avisa a `reopen_hooks`; las acciones `series_*`, `copy_cancel` y `question_expired` pasan a `Recurring.apply`; `act()` añade `field` a la respuesta de error (tests primero).** RF-14, RF-29, RF-33, RF-38, RF-40, RF-59, RF-65, RF-67
 - Depende de: T14, T5
 - Toca: hermes/taskedit.py, hermes/status.py (compartido), tests/test_taskedit.py, tests/test_status.py
 - Paralelo: no
 - Hecho cuando: los tests se han visto en rojo y pasan: `say` devuelve `awaits: true` tras una pregunta sin botones y la pregunta queda en el canal `page`; `edit` con `scope: forward` guarda en la copia y en la plantilla, con `once` solo en la copia, y sobre una copia que ya cambió responde «Esa tarea ya cambió»; `due_day` cambia la fecha conservando `all_day = 1` y la fecha, hora o vencimiento no piden `scope`; `delete` de una copia activa responde «Esa tarea ya cambió. Recarga la página.» y una tarea normal se borra como hoy; reabrir una copia o uno de sus pasos llama a `reopen_hooks`; las acciones nuevas llegan a `Recurring.apply`; un `FormError` vuelve como `{"error", "field"}`; por HTTP, los POST nuevos sin token dan 403 y la lista de rutas permitidas, Host, Origin y sesiones no cambian; el comando de tests está en verde.

- [x] **T16. Marca 🔁 en «¿Qué sabes de…?» (`search.py`) y en «Planear mi día» (`dayplan.py`) con un `mark` inyectado (tests primero).** RF-48
 - Depende de: T4
 - Toca: hermes/search.py, hermes/dayplan.py, tests/test_search_links.py, tests/test_dayplan.py
 - Paralelo: sí
 - Hecho cuando: los tests se han visto en rojo y pasan: con un `mark` falso, las tareas listadas llevan « · 🔁 cada 5 días» cuando la marca lo da y nada si devuelve ""; sin `mark` ambas funciones responden como hoy; el comando de tests está en verde.

- [x] **T17. Voz con preguntas sin botones: `homevoice.py` escucha la siguiente frase 120 s sin palabra de activación tras `awaits_answer`, la atiende con el canal `home` o dice el texto de vencimiento; `pagevoice.py` con el canal `page` y `awaits` en el resultado (tests primero).** RF-36, RF-39, RF-65
 - Depende de: T10
 - Toca: hermes/homevoice.py, hermes/pagevoice.py, tests/test_homevoice.py, tests/test_pagevoice.py
 - Paralelo: sí
 - Hecho cuando: los tests se han visto en rojo y pasan, con grabación y asistente falsos: tras una respuesta con `awaits_answer`, `record_utterance` se llama con 120 s de espera, sin pitido ni palabra de activación, y la frase va a `handle_text(..., spoken=True, channel="home")`; si no llega, se dice el texto de `expire_question("home")` (inyectado); sin `awaits_answer` la voz en casa funciona como hoy; `pagevoice` pasa `channel="page"` y devuelve `awaits`; el comando de tests está en verde.

- [x] **T18. Conexión en `__main__.py`: crear `Recurring` y engancharlo (ganchos del asistente, `always_ticks` y `extra_ticks`, botones, `TaskEditor.recurring`, `reopen_hooks`, `mark` de `search` y `dayplan`, `expire_question` de la voz en casa y la fuente `tasks` con `{**tasks_snapshot(...), **recurring.snapshot()}`).** RF-8, RF-20, RF-33, RF-36, RF-39, RF-48, RF-55, RF-65, RF-68
 - Depende de: T15, T16, T17, T4
 - Toca: hermes/__main__.py (compartido), tests/test_recurring.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde, con un test que comprueba con las piezas conectadas como en `__main__.py` (asistente, scheduler y `TaskEditor` con SQLite en memoria y modelo falso) que una frase con periodicidad crea la serie, que el ciclo del scheduler hace aparecer la copia, que un botón `rcancel1:<id>` la cancela y que `/tasks` trae `recurring`; `python -m hermes check` no da errores nuevos; ninguna otra función del arranque cambia.

## Lote D — Página, eval y verificación

- [ ] **T19. Demo: conectar `Recurring` en `tests/browser/demo_server.py` como en `__main__.py` y añadir series ficticias (en curso, en pausa, con copia activa, con copia de solo el día y una vacía de pasos) y copias en Terminadas.** RNF-6
 - Depende de: T18
 - Toca: tests/browser/demo_server.py
 - Paralelo: no
 - Hecho cuando: `tests/browser/demo_server.py` (también con `--simular`) arranca en 47823 y `GET /tasks` trae `recurring` con las series ficticias y las copias con `series_id` y `all_day`; las acciones `series_*` y `copy_cancel` responden por `/tasks` con Origin y token; sin datos reales; `--parar-con` sigue funcionando; el comando de tests está en verde; la demo queda parada y su carpeta borrada.

- [ ] **T20. Sección Recurrentes (`<section id="recurring">` debajo de `#groups`): cabecera con minimizar (recordado en `localStorage`), contador y «Nueva» (todavía sin formulario), filas con glifo, título, «● categoría · intervalo · modo», estado y Pausar/Reanudar, orden, estado vacío y oculta con el interruptor apagado; componentes en `docs/design.md`.** RF-42, RF-44, RF-45, RF-47, RF-50, RF-52, RF-53, RF-54
 - Depende de: T19, T15
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Checkpoint: visual
 - Hecho cuando: el comando de tests está en verde, con los textos nuevos en `TEXTOS_SPEC_003` y `tests/test_design_tokens.py` en verde sin tokens nuevos; verificación [P2] con la demo: la sección sale debajo de las tarjetas en Lista y Calendario y con cualquier filtro, sin contar en los contadores ni en los filtros; cada fila muestra título, intervalo legible, modo y estado según RF-42 («En pausa» con su glifo, «Vuelve el …», «Activa desde … · vuelve …»); Pausar y Reanudar cambian el estado y el foco vuelve a su botón tras repintar (`data-focus`); sin series sale el texto de RF-47 con «Nueva»; con el interruptor apagado no se ve; `aria-label` con el título en el título y en Pausar/Reanudar, Tab en orden visual y Enter y Espacio; 44×44 px a 375 px; `medir.js` sin desbordes ni contrastes por debajo de RF-54; capturas del checkpoint a 375×812 y 1280×800 en claro y en oscuro aprobadas por el usuario.

- [ ] **T21. Formulario de la serie (`<dialog id="series-form">`, hoja inferior a ≤ 640 px): crear con «Nueva» y editar desde el título de la fila, campos en el orden del apartado 6.3 del plan, modo solo en días y semanas, validación con borde, `aria-invalid` y texto por campo (también el `field` del servidor), «Guardar» con `aria-busy` y «Borrar serie» con `ask()`.** RF-15, RF-43, RF-46, RF-52, RF-53, RF-54, RF-58, RF-59, RF-70
 - Depende de: T20
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde, con los textos nuevos en `TEXTOS_SPEC_003`; verificación [P2] con la demo: «Nueva» abre el formulario vacío y crea una serie que sale en la sección (y su primera copia, si toca hoy); el título de una fila lo abre con la plantilla y guardar actualiza la fila sin tocar la copia activa; con «Días de la semana» o «Un día del mes», «Desde que se completa» queda desactivado con su ayuda; sin título, sin intervalo, sin días o con «400» no se guarda y cada campo dice qué falta o el rango, con el foco en el primero; con la categoría vacía la serie queda en «personal»; «Borrar serie» pide confirmación y deja la copia activa como tarea normal; el foco entra al abrir, Escape y ✕ cierran sin hacer nada y devuelven el foco al control que lo abrió; a 375 px es hoja inferior con «Guardar» fijo, sin desplazamiento horizontal y con 44×44 px; claro y oscuro con `medir.js` sin contrastes por debajo de RF-54; consola y peticiones sin errores.

- [ ] **T22. Marcas y copias con solo el día en las tareas de la página: «🔁 cada 5 días» en la copia activa, solo «🔁» en Terminadas si sigue vinculada y nada si se desvinculó o con el interruptor apagado; copia sin hora con «Hoy», «Mañana» o «jue 12 nov», vencida desde el final de su día, en «Para hoy» si es de hoy, y el campo «Inicio» como fecha con `due_day` en el editor.** RF-18, RF-25, RF-40, RF-48, RF-50, RF-54
 - Depende de: T21
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde; verificación [P2] con la demo: la copia activa lleva «🔁 cada 5 días» en su tarjeta y en «Atrasadas» con la fecha en que tocaba; en Terminadas las copias vinculadas llevan solo 🔁 y las desvinculadas ninguna marca; las tareas con Insistir siguen con 🔔; la copia sin hora muestra solo el día, no sale atrasada el mismo día y cuenta en «Para hoy»; en el editor su «Inicio» es de tipo fecha y guardar conserva el día sin hora; posponerla con «Mañana» le pone hora como a cualquier tarea; con el interruptor apagado desaparecen las marcas 🔁; 375×812 y 1280×800, claro y oscuro, sin desplazamiento horizontal ni solapes.

- [ ] **T23. Diálogo de elección (`<dialog id="choice">`) y preguntas en la página: el botón de borrar de una copia activa pregunta «Solo esta vez / Para siempre / No» y llama a `copy_cancel` (con el interruptor apagado, la confirmación de hoy y cancelar «Solo esta vez»); el editor pregunta «Solo esta vez / También las próximas» antes de guardar y envía `scope`; tras `awaits: true` en `say` o `speak`, `question_expired` a los 120 s y el texto en el aviso; «Esa tarea ya cambió» en el aviso.** RF-33, RF-34, RF-35, RF-36, RF-38, RF-39, RF-52, RF-53, RF-54, RF-65, RF-67
 - Depende de: T22
 - Toca: hermes/status.py (compartido), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Hecho cuando: el comando de tests está en verde, con los textos nuevos en `TEXTOS_SPEC_003`; verificación [P2] con la demo: el botón de borrar de una copia activa abre el diálogo con las tres opciones (etiquetas con el título); «Solo esta vez» deja la copia en Terminadas y la serie sigue; «Para siempre» la deja en Terminadas y quita la serie de Recurrentes; «No», Escape y ✕ no hacen nada y devuelven el foco al botón de borrar; en una tarea normal o desvinculada sale la confirmación de hoy; cambiar la categoría de una copia en el editor pregunta antes de enviar y sin elegir no guarda nada; cambiar la fecha no pregunta; escribir en la caja de arriba una frase que cancela una copia (en la demo, con un título ficticio) muestra «¿Solo esta vez o para siempre?» y, sin respuesta, a los 120 s «No cancelé nada.»; una acción tardía muestra «Esa tarea ya cambió»; a 375 px los botones van a todo el ancho uno por fila; claro y oscuro sin contrastes por debajo de RF-54; consola y peticiones sin errores.

- [ ] **T24. Frases de prueba del modelo real: `ROUTE_CASES` en `evals/eval_intents.py` con al menos 4 casos de recurrente, Insistir, hábito y pago, incluidos los casos límite de RNF-5, medidos con el mismo orden de lectura de Hermes.** RF-12, RF-13, RF-63, RF-64
 - Depende de: T11
 - Toca: evals/eval_intents.py
 - Paralelo: sí
 - Hecho cuando: `ROUTE_CASES` tiene al menos 4 casos de cada tipo, entre ellos «todos los días tomar la medicina», «pagar la luz el 5 de cada mes», «nuevo hábito: …», «pagué la luz 345», «cada hora …», «todos los días a las 8 … y repítemelo cada 30 minutos», «cada quincena …», «martes por medio …» y «dos veces por semana …», todos con textos ficticios; el script compila (`-W error::SyntaxWarning`) y no entra en la suite de tests; si Ollama está disponible se ejecuta a mano con el modelo local y se informa del resultado por tipo (si no, se deja indicado); el comando de tests está en verde.

- [ ] **T25. Verificación completa de la interfaz (RNF-6) con la demo a 375×812 y 1280×800, en claro, en oscuro y con teclado, y comprobación sin capturas en 47822; corrección de lo que salga.** RF-1, RF-2, RF-6, RF-15, RF-33, RF-38, RF-42 a RF-54, RF-58, RF-59, RF-60
 - Depende de: T23, T19
 - Toca: hermes/status.py (compartido) (solo correcciones que salgan de la verificación), tests/test_page_texts.py, docs/design.md
 - Paralelo: no
 - Hecho cuando: con la demo pasan en los dos anchos y en los dos modos todas las comprobaciones de T5 y T20 a T23 (Tab, Enter, Espacio y Escape incluidos), con la consola y las peticiones fallidas sin errores y `medir.js` sin desbordes, sin zonas pulsables por debajo de 44×44 px a 375 px y sin contrastes por debajo de RF-54; `docs/design.md` recoge los componentes nuevos (sección, fila de serie, formulario, selector de días y diálogo de elección); en 47822, tras reiniciar Hermes, la sección Recurrentes, el interruptor en Ajustes → Funciones, «No insistir entre» y el ajuste del resumen se ven sin errores en la consola, sin crear datos; si hubo correcciones, el comando de tests sigue en verde; los procesos de la demo quedan parados y sus carpetas borradas.

- [ ] **T26. Prueba final en la copia real de Hermes (http://127.0.0.1:47822) con datos temporales neutros «SPEC003», sin verbos de acción, y reinicio.** RF-7, RF-8, RF-17, RF-46, RF-49, RF-60, RNF-2, RNF-3, RNF-7
 - Depende de: T25, T24
 - Toca: ninguna ruta del repositorio (solo datos temporales de la copia real, que se borran)
 - Paralelo: no
 - Hecho cuando: el comando de tests (también con `-W error::SyntaxWarning`) está en verde; Hermes se reinicia con `schtasks` como indican las reglas comunes y arranca con la base migrada sin errores en el registro; las tareas que ya insistían siguen con su intervalo y 🔔 y la hora del resumen es la misma (solo se informan cantidades); desde la caja de arriba se crea una serie con una frase neutra (por ejemplo, «cada 5 días nota SPEC003») y desde «Nueva» otra («nota SPEC003 dos», días de la semana); ambas salen en Recurrentes con su estado y la primera con su copia 🔁 en la tarjeta de su categoría; las dos series se borran desde Recurrentes y después sus copias, ya desvinculadas, con su botón de borrar; el interruptor «Tareas recurrentes» y el ajuste del resumen quedan como estaban; no queda ningún dato «SPEC003».

## Cobertura RF → tareas

| RF / RNF | Tareas |
|---|---|
| RF-1, RF-2 | T1, T5, T25 |
| RF-3, RF-4, RF-5 | T1 |
| RF-6 | T3, T5, T25 |
| RF-7 | T1, T26 |
| RF-8 | T7, T11, T18, T26 |
| RF-9 | T7 |
| RF-10, RF-11 | T7, T11 |
| RF-12, RF-13 | T7 (RF-12), T11, T24 |
| RF-14 | T8, T11, T15 |
| RF-15 | T14, T21, T25 |
| RF-16 | T7, T11 |
| RF-17 | T6, T11, T26 |
| RF-18 | T8, T11, T22 |
| RF-19 | T6, T8, T11 |
| RF-20, RF-21 | T6, T12 (RF-20 también T18) |
| RF-22, RF-23 | T6, T11 |
| RF-24 | T10, T11 |
| RF-25 | T8, T11, T22 |
| RF-26 | T8, T11 |
| RF-27 | T6, T12 |
| RF-28 | T6 |
| RF-29 | T11, T15 |
| RF-30 | T8, T12 |
| RF-31 | T10, T12 |
| RF-32 | T6, T12 |
| RF-33 | T13, T14, T15, T18, T23, T25 |
| RF-34 | T6, T11, T13, T23 |
| RF-35 | T8, T13, T14, T23 |
| RF-36 | T10, T13, T17, T18, T23 |
| RF-37, RF-41 | T13 |
| RF-38 | T15, T23, T25 |
| RF-39 | T10, T13, T17, T18, T23 |
| RF-40 | T8, T15, T22 |
| RF-42 | T7, T14, T20, T25 |
| RF-43 | T6, T14, T21 |
| RF-44 | T14, T20 |
| RF-45 | T6, T12, T14, T20 |
| RF-46 | T8, T14, T21, T26 |
| RF-47 | T14, T20 |
| RF-48 | T10, T11, T16, T18, T22 |
| RF-49 | T9, T26 |
| RF-50 | T11, T12, T20, T22 |
| RF-51 | T2, T5 |
| RF-52, RF-53 | T20, T21, T23, T25 |
| RF-54 | T5, T20, T21, T22, T23, T25 |
| RF-55 | T12, T18 |
| RF-56 | T10, T12 |
| RF-57 | T11, T14 |
| RF-58, RF-59 | T7, T14, T21 (RF-59 también T15) |
| RF-60 | T3, T4, T5, T26 |
| RF-61, RF-69 | T4 |
| RF-62 | T4, T12 |
| RF-63 | T7, T11, T24 |
| RF-64 | T7, T11, T13, T24 |
| RF-65 | T7, T10, T13, T15, T17, T18, T23 |
| RF-66 | T10, T13 |
| RF-67 | T13, T15, T23 |
| RF-68 | T12, T18 |
| RF-70 | T6, T14, T21 |
| RF-71 | T11, T14 |
| RNF-1 | T7, T11 (frases locales y deterministas) |
| RNF-2 | T15, T26 |
| RNF-3 | T8, T26 |
| RNF-4 | T1, T6 a T17 |
| RNF-5 | T24 |
| RNF-6 | T19, T20, T25 |
| RNF-7 | T5, T25, T26 |
| RNF-8 | T5, T20, T21, T23 |
| RNF-9 | todas |
