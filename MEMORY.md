# Memory

Memoria del proyecto entre sesiones. Máximo ~50 líneas: reescribe por secciones, resume o
elimina lo que ya no aporte. El detalle vive en `docs/` y `specs/`. Sin claves ni datos personales.

## Estado actual
- 001 «Rediseño visual» en master (lenguaje y excepciones E1–E9 en `docs/design.md`); 002 integrada
  o en la base de la 003 (su commit 823dc38 ya está en el historial de la rama de la 003).
- 003 «Tareas recurrentes e Insistir» implementada en `spec/003-tareas-recurrentes` (26 tareas,
  4 lotes, 945 tests en verde): Insistir 🔔 (/repetir alias), hábitos 🌱, resumen de la mañana
  apagable y series recurrentes (`recurrence.py` puro, `recurring.py` vía Store; tabla `series`,
  `tasks.series_id`, `tasks.all_day`). Copia de la base en `~/.hermes/backups/spec003-20261201-2152/`.
- `tests/browser/demo_server.py --simular`: modelo ficticio sin red («lento», «falla», «pregunta»).

## Decisiones (con su porqué)
- Un acento por pantalla, claro/oscuro según el sistema, fuente local (CSP `font-src 'self'`).
- Verificación P2: demo ficticia en 47823/47825 sin parar el real; en 47822 sin capturas al cerrar lote.
- 002: lo escrito en una tarjeta es orden normal; `category` opcional en «say», sin tocar seguridad.
- 003: la periodicidad la lee el código (límites exactos); el resto, el modelo local. Días de la
  semana sin «cada/los/todos los» no crean serie (se confundirían con una fecha puntual).
- 003: una copia es una tarea normal con `series_id`/`all_day`; sin hora vence a las 23:59:59.
- 003: con el resumen apagado, Pagos, Planear mi día y Correos siguen a su hora (última o 07:30);
  con el interruptor apagado, Insistir sigue en las copias (RF-50 no lo apaga).
- 003: copia de serie en pausa se cancela sin preguntar («Quedará en Terminadas»). Formulario:
  «Cada N» desde 1, máx. 15 pasos, Insistir 5–1440 min. `live_copy` público para `taskedit.py`.

## Deudas aceptadas
- Pantallas de `remote.py` en negro y dorado (seguridad: necesitan su spec).
- Fuente con `no-store`; coordenadas de ejemplo en `settings.py` (pasar a 0.0,0.0).
- Privados usados desde fuera: `taskedit.py` → `assistant._clean_category`; `recurring.appear` → `store._lock`.
- 003: «cero» en letras no es número; una copia sin hora desvinculada conserva `all_day`; sin
  `allowed_chat_id` no hay scheduler ni copias a medianoche; falta ayuda de Telegram de recurrentes.
- Eval: el modelo puede poner Insistir en una serie sin pedirlo, y toma «pagué el almuerzo 80»
  como completar una tarea (previo a la 003). Vigilar en `evals/`.
- Borrar a mano: `%TEMP%\hermes-demo-ejw3jkzv`; dos `pythonw` del venv del 18 nov sin identificar.
- Smart App Control desactivado para el python del venv; quizá no se pueda reactivar.

## Pendiente de decidir
- Si P2, «textos neutros en el Hermes real» y «copia de la base antes de migrar» pasan a CLAUDE.md.

## Aprendizajes y errores a evitar
- Hermes real: NUNCA textos de prueba con verbos de acción (en la 002 uno canceló una tarea real);
  textos neutros con marca («… SPEC00N») y borrar solo con el botón de la página.
- Reiniciar: `schtasks /End /TN "Hermes"` (Git Bash: `MSYS_NO_PATHCONV=1`), esperar 47822 libre y
  `schtasks /Run`. Demo: parar con `--parar-con`, no con taskkill.
- Exigir el test en rojo antes del código: los subagentes se lo saltaron en T18, T23 y T24.
- `x or 1` convierte un 0 explícito en 1 (fallo de RF-16): comprobar `is None`.
- Datos de la demo calculados con la lógica real, no con fechas forzadas (checkpoint de T20).
- Playwright guarda capturas en la raíz: moverlas a `specs/NNN/checkpoint/`. Tras pasar a modo
  oscuro, esperar 1 s antes de medir contraste (la transición da falsos fallos).
- Identificadores en inglés; `ConnectionAbortedError` intermitente en tests de red: repetirlos.

## Próximos pasos
1. El usuario integra la rama de la 003 y hace push.
2. Borrar la copia de la base de la 003 cuando se confirme que todo va bien.
3. Spec del rediseño de `remote.py`; spec de ruff; deudas menores.
