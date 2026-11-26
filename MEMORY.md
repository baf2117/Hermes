# Memory

Memoria del proyecto entre sesiones. Máximo ~50 líneas: reescribe por secciones, resume o
elimina lo que ya no aporte. El detalle vive en `docs/` y `specs/`. Sin claves ni datos personales.

## Estado actual
- Spec 001 «Rediseño visual» integrada en master; lenguaje visual y excepciones E1–E9 en
  `docs/design.md`.
- Spec 002 «Tareas desde su categoría e indicador de carga» implementada en
  `spec/002-tareas-categoria-carga`, validación APROBADA, 602 tests en verde.
- `tests/browser/demo_server.py --simular`: modelo ficticio sin red («lento» 25 s, «falla», «pregunta»).

## Decisiones (con su porqué)
- Un solo acento por pantalla, sin tema negro y dorado, claro/oscuro según el sistema; fuente
  local (`FONT_FILES`, CSP `font-src 'self'`) para cumplir «sin recursos externos».
- Verificación P2: demo con datos ficticios en 47823/47825 sin parar el Hermes real; en 47822 se
  comprueba sin capturas al cerrar cada lote (desviación aceptada en las specs 001 y 002).
- 002 sin interruptor en Ajustes → Funciones: mejora de la vista Tareas, que ya se apaga (C-01).
- 002: lo escrito en una tarjeta se atiende como orden normal; la categoría se fija solo en
  tareas nuevas y sus pasos (no en pasos existentes ni recordatorios) y luego se puede corregir.
  Va en un campo opcional `category` de «say» (`Store.new_tasks` con ContextVar), sin tocar la
  seguridad de `status.py`.
- Barra de carga en verdín pese al principio 1 (E9, pedida por el usuario); con reducir
  movimiento, opacidad 1 → 0,7 (0,45 bajaba el contraste de 3:1).
- Con 401/403 la página va al acceso o recarga y el texto escrito se pierde (aceptado).
- `renderTasks` devuelve el foco al control con el mismo `data-focus` tras repintar.

## Deudas aceptadas
- Pantallas de `remote.py` en negro y dorado (seguridad: necesitan su spec).
- Fuente con `no-store`; coordenadas de ejemplo en `settings.py` (pasar a 0.0,0.0).
- El test de textos no detecta palabras sueltas nuevas en minúsculas; hover del editor sin señal.
- Smart App Control desactivado para el python del venv; quizá no se pueda reactivar.
- `docs/design.md`: la regla «Máximo 300 ms … salvo E3 y E4» podría citar E8.
- `sendOrder`: si algo lanzara tras `finishSend` en la rama de éxito, el catch lo repetiría y
  podría borrar un envío nuevo de la misma clave (hoy no pasa).
- `taskedit.py` usa `assistant._clean_category` (privado) y `isinstance(tuple)` sobre «say».
- El test de «respuesta desde la caja de arriba» no simula una pregunta pendiente real.
- Carpeta temporal antigua de la demo en %TEMP% (`hermes-demo-*`) para borrar a mano.

## Pendiente de decidir
- Si P2 y «textos neutros en el Hermes real» pasan a regla en CLAUDE.md.

## Aprendizajes y errores a evitar
- En el Hermes real, NUNCA textos de prueba con verbos de acción (borrar, cancelar, completar…):
  se atienden como orden; en la 002 uno canceló una tarea real. Usar textos neutros con marca
  («… SPEC002») y borrar solo con el botón de la página.
- Reiniciar Hermes: `schtasks /End /TN "Hermes"` (en Git Bash con `MSYS_NO_PATHCONV=1`), esperar
  a que 47822 quede libre y `schtasks /Run`. Matar el PID deja la tarea atascada.
- Parar la demo con `--parar-con`, no con taskkill (no borra su carpeta temporal).
- Identificadores nuevos en inglés aunque el pseudocódigo del plan esté en español.
- `ConnectionAbortedError` intermitente en los tests de red: repetirlos.

## Próximos pasos
1. El usuario integra la rama de la 002 y hace push.
2. Spec del rediseño de `remote.py`; spec de ruff.
3. Deudas menores (`no-store`, coordenadas, carpeta temporal de la demo).
