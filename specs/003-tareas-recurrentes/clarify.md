# Clarificación — Spec 003

## Ronda 1

Estado de la spec: borrador · 25 detecciones (5 altas, 13 medias, 7 bajas)

## C-01 · El resumen de la mañana no se puede apagar
- Categoría: 1
- Severidad: Alta
- Dónde: RF-30, RF-55, RF-50, casos límite («Copia sin hora de aviso con el resumen apagado»), criterios de finalización
- Detección: En Ajustes, «Resumen de la mañana» (`HERMES_SUMMARY_TIME`) es de tipo `time`, no `time_off` como «Cierre del día» o «Revisión de la semana», y el scheduler lo envía siempre (hermes/settings.py:69, hermes/scheduler.py). Hoy no existe el estado «resumen apagado» del que dependen RF-55 y la rama final de RF-30, así que esos requisitos no se pueden verificar tal como están escritos. La spec no dice que haya que crear ese estado.
- Estado: resuelta
- Decisión: El resumen de la mañana se podrá apagar como «Cierre del día» y «Revisión de la semana» (Parte C, HU-12, RF-60 y RF-61); apagado no se envía. Se mantienen RF-30 y RF-55: con el resumen apagado, las copias sin hora reciben un mensaje propio a la hora del resumen, que es la última configurada o, si nunca la hubo, la hora por defecto actual (RF-62).

## C-02 · Quitar o añadir pasos de una copia: RF-37 y RF-38 se contradicen
- Categoría: 2
- Severidad: Alta
- Dónde: RF-37, RF-38, RF-39
- Detección: RF-37 dice que cancelar o borrar un paso de una copia se hace «como hoy, sin preguntar y sin afectar a la serie». RF-38 dice que quitar pasos pregunta «Solo esta vez / También las próximas». Además, en el editor de la página añadir un paso (`add_step`), cancelarlo (`cancel`) o renombrarlo (desde su propio editor) se aplica al momento y no pasa por el botón Guardar (hermes/status.py:2459, 2529), así que «preguntará antes de guardar» no tiene un momento definido para los pasos.
- Estado: resuelta
- Decisión: Añadir, quitar, renombrar o cancelar pasos de una copia se aplica solo a esa copia, al momento y sin preguntar; los pasos de las próximas se cambian en la plantilla desde Recurrentes (RF-37). La pregunta «Solo esta vez / También las próximas» queda para título, categoría y los demás campos de la copia (RF-38, RF-39).

## C-03 · «Fecha» de una copia sin hora de aviso
- Categoría: 1
- Severidad: Alta
- Dónde: RF-18, RF-30, RF-31, RF-56
- Detección: RF-18 da a cada copia «fecha el día en que aparece» aunque no tenga hora. Pero una tarea solo guarda un instante (`due_at`), y hoy una fecha sin hora toma la «Hora por defecto de una tarea» (09:00) y manda su aviso ⏰ a esa hora (hermes/assistant.py:499). Así no se puede comprobar si una copia sin hora tiene fecha, cuál, ni si manda un aviso, que RF-30 descarta («si no, el resumen»).
- Estado: resuelta
- Decisión: Una copia sin hora de aviso lleva solo el día, no toma la «Hora por defecto de una tarea» ni manda aviso ⏰ propio; la nombra el resumen (o el mensaje de RF-55). Definición nueva y RF-18 y RF-30 ajustados.

## C-04 · Borrar desde la página no es cancelar: la copia no quedaría en Terminadas
- Categoría: 2
- Severidad: Alta
- Dónde: Definiciones («Cancelar una copia»), RF-25, RF-33, RF-34, RF-35, RF-29 («restaurarla»)
- Detección: La spec llama cancelar a «quitarla desde la página con su botón de borrar». Pero ese botón hace un borrado lógico (`delete_task` pone `deleted_at`) y `finished_tasks` excluye las borradas, así que la tarea desaparece también de Terminadas (hermes/store.py:424-441, hermes/taskedit.py:162). Eso choca con RF-25 y RF-35 («quedará en Terminadas»). Tampoco se define qué pasa con la confirmación que ya muestra la página («¿Borrar «…»? Dejará de aparecer…», hermes/status.py:2517-2523): si sigue antes de la pregunta de RF-33 o la reemplaza.
- Estado: resuelta
- Decisión: En una copia, el botón de borrar de la página muestra «Solo esta vez / Para siempre / No» en lugar de la confirmación actual y cancela la copia (queda en Terminadas), no la borra. Las tareas normales siguen como hoy. Ajustados la definición «Cancelar una copia», RF-25, RF-33 a RF-35 y RF-29 (se quita «restaurarla»).

## C-05 · «Hora límite de la plantilla» sin definir
- Categoría: 1
- Severidad: Alta
- Dónde: RF-19, Definiciones («Plantilla»), RF-11, RF-43, RF-58
- Detección: RF-19 usa «la hora límite de la plantilla si la tiene», pero ni la definición de plantilla ni RF-11, RF-43 o RF-58 incluyen ese campo. Tampoco se dice a qué hora vence la copia si no lo hay. Con fecha límite relativa 0 («vence el mismo día»), la hora decide si avisa de vencida justo al aparecer a las 00:00, cosa que RF-30 prohíbe.
- Estado: resuelta
- Decisión: No existe hora límite en la plantilla; la copia vence al final de su día límite. Quitada la mención de RF-19 y añadido a la definición de plantilla.

## C-06 · Copia con Insistir y sin hora de aviso
- Categoría: 3
- Severidad: Media
- Dónde: RF-11, RF-18, RF-30, RF-32
- Detección: Hoy, Insistir sin fecha «empieza ya» (hermes/assistant.py:571-572). En una copia que aparece a las 00:00 eso significaría insistir desde la medianoche siempre que «No insistir entre» no cubra esa hora, lo que contradice RF-30. La spec no define desde cuándo insiste una copia sin hora de aviso.
- Estado: resuelta
- Decisión: Insistir en una copia sin hora empieza a la hora del resumen; con el resumen apagado, a la hora del mensaje propio de RF-55 (RF-32, RF-62).

## C-07 · Frase con periodicidad de días y además Insistir en minutos u horas
- Categoría: 2
- Severidad: Media
- Dónde: RF-11, RF-12
- Detección: RF-11 guarda Insistir en la plantilla («cada lunes … e insísteme cada 30 min»). RF-12 dice que si «la periodicidad pedida está en minutos u horas» no se crea serie. En una frase con las dos («todos los días a las 8 tomar la medicina y repítemelo cada 30 minutos») no está claro cuál de los dos manda.
- Estado: resuelta
- Decisión: Con periodicidad de días o más e Insistir en minutos u horas, se crea la serie e Insistir va como opción de la plantilla (RF-12).

## C-08 · «Cada N semanas» con días de la semana
- Categoría: 3
- Severidad: Media
- Dónde: RF-9, RF-17, RF-28
- Detección: No se define «cada 2 semanas los martes» ni «lunes por medio». Por RF-17 y RF-28, en «cada N semanas» la primera copia sale hoy y fija el día de la semana. Dicho un viernes, la serie quedaría en viernes en vez de martes, y RF-9 no dice si esa combinación se admite o se rechaza (RF-16).
- Estado: resuelta
- Decisión: Se admite «cada N semanas» con días de la semana («cada 2 semanas los martes», «martes por medio»), en fecha fija (definición de Intervalo, RF-9, RF-10, RF-17, RF-28, RF-63).

## C-09 · Frontera de lo que «se entiende» como periodicidad
- Categoría: 1
- Severidad: Media
- Dónde: RF-9, RF-16, Fuera de alcance («anuales … se cubren con “cada 12 meses”»)
- Detección: No se puede verificar qué pasa con frases habituales que no son literalmente uno de los cuatro tipos: «cada año», «cada quincena», «dos veces por semana», «los fines de semana», «entre semana» o «de lunes a viernes», «cada dos días». No está dicho si se traducen a un tipo admitido, se rechazan con RF-16 o se tratan como tarea normal.
- Estado: resuelta
- Decisión: «Cada año» = cada 12 meses, «cada quincena» = cada 2 semanas, «cada dos días» = cada 2 días, «entre semana»/«de lunes a viernes» = lunes a viernes, «los fines de semana» = sábado y domingo (RF-63). «Dos veces por semana» sin días: Hermes pregunta qué días (RF-64).

## C-10 · Cancelar o editar una copia desde la caja de la página o con la voz de la página
- Categoría: 3
- Severidad: Media
- Dónde: RF-33, RF-36, RF-38, RF-39
- Detección: La caja de arriba, el campo de las tarjetas y el micrófono de la página llaman a `handle_text` y devuelven solo texto, sin botones (hermes/taskedit.py:80-100, hermes/pagevoice.py:106). Las preguntas de RF-33 y RF-39 se definen con botones, y la versión hablada de RF-36 y RF-39 solo «por voz en casa». No se define cómo se comporta «cancela regar las plantas» o «ponla en trabajo» escrito o dicho en la página.
- Estado: resuelta
- Decisión: Desde la caja de arriba, el campo de las tarjetas o el micrófono de la página, Hermes pregunta en texto «¿Solo esta vez o para siempre?» (o, al editar, «¿Solo esta vez o también las próximas?»), igual que por voz en casa; la respuesta es la siguiente frase dentro de 2 minutos, sin palabra de activación (RF-36, RF-39, RF-65).

## C-11 · Cancelación masiva con copias activas
- Categoría: 3
- Severidad: Media
- Dónde: RF-33, RF-34, RF-35
- Detección: «Cancela todas mis pendientes» ya pide una confirmación y cancela todas las tareas (hermes/assistant.py:100-102, 697-733). No se define si con copias activas pregunta «Solo esta vez / Para siempre» por cada una, las trata como «Solo esta vez» o las excluye.
- Estado: resuelta
- Decisión: «Cancela todas mis pendientes» trata las copias como «Solo esta vez» y las series siguen (RF-66).

## C-12 · Botones de pregunta que se pulsan tarde
- Categoría: 3
- Severidad: Media
- Dónde: RF-33, RF-35, RF-39
- Detección: Los botones de Telegram no caducan y RF-33 y RF-39 no fijan plazo. No se define qué pasa si se pulsa «Para siempre», «Solo esta vez» o «También las próximas» cuando esa copia ya se completó, ya no es la activa, se desvinculó o la serie se pausó, terminó o se borró.
- Estado: resuelta
- Decisión: Un botón de pregunta pulsado cuando la copia ya se completó, ya no es la activa o se desvinculó, o la serie se pausó, terminó o borró, no hace nada y responde «Esa tarea ya cambió» (RF-67).

## C-13 · «Sin respuesta» por voz sin plazo
- Categoría: 1
- Severidad: Media
- Dónde: RF-36
- Detección: «SI no hay respuesta … no cancelará nada» no dice cuánto se espera, ni si la respuesta necesita decir la palabra de activación, ni si una frase posterior que no tiene que ver cuenta como respuesta. Así no se puede probar.
- Estado: resuelta
- Decisión: Plazo de 2 minutos también en la voz de casa; la respuesta es la siguiente frase, sin palabra de activación; sin respuesta en el plazo o si la frase no es una respuesta, no cancela (lo editado queda solo en la copia) y lo dice (RF-65).

## C-14 · Lo que pasa con las copias mientras el interruptor está apagado
- Categoría: 3
- Severidad: Media
- Dónde: RF-50, RF-45
- Detección: Con el interruptor apagado, completar o cancelar una copia «no programa la siguiente». Al volver a encenderlo, RF-45 calcula «según la última copia completada», pero no se dice si cuenta la completada con el interruptor apagado. Tampoco se dice si una cancelación hecha entonces equivale a «Solo esta vez» o deja la serie sin copia ni fecha, ni si la copia sigue vinculada a efectos de RF-29.
- Estado: resuelta
- Decisión: Completar o cancelar una copia con el interruptor apagado cuenta igual (cancelar, como «Solo esta vez»); la copia sigue vinculada y al encenderlo se calcula la siguiente desde ahí (RF-50, RF-45).

## C-15 · Recálculo al editar intervalo o modo
- Categoría: 1
- Severidad: Media
- Dónde: RF-43, RF-28
- Detección: «Recalculará cuándo vuelve si cambió el intervalo o el modo» no dice desde qué referencia. Por ejemplo: qué día ancla «cada N semanas» o «cada N días» en fecha fija tras el cambio (RF-28 usa la primera copia), cómo se pasa de «desde que se completa» a «fecha fija» sin copia completada, o si la copia activa pasa a «atrasada» con el nuevo intervalo.
- Estado: resuelta
- Decisión: Al cambiar intervalo o modo, la siguiente fecha se cuenta desde la última copia (aparición o completado según el modo) y la copia activa no pasa a atrasada por el cambio (RF-43, RF-28).

## C-16 · «Atrasada» choca con las «Atrasadas» que ya existen, y con las copias de fecha pasada
- Categoría: 2
- Severidad: Media
- Dónde: Definiciones («Atrasada»), RF-21, RF-27, RF-31, RF-48
- Detección: El resumen y los avisos ya usan «Atrasadas» para las tareas con fecha pasada (hermes/assistant.py:278, 358, 380). Una copia pendiente cuya fecha pasó podría salir en las dos listas, o salir como atrasada por fecha sin serlo según RF-21. Además, RF-27 crea copias con una fecha ya pasada, y no está claro si «aparecieron ese día» a efectos de RF-31 ni qué etiqueta llevan.
- Estado: resuelta
- Decisión: No hay etiqueta propia «atrasada»: una copia con fecha pasada sale solo en la lista «Atrasadas» que ya existe, con 🔁 y la fecha en que tocaba. Las copias creadas tarde al arrancar llevan la fecha del día en que les tocaba (definición, RF-21, RF-27, RF-31, RF-42, RF-48, RF-54).

## C-17 · Las series terminadas no se pueden borrar de verdad
- Categoría: 6
- Severidad: Media
- Dónde: RF-35, RF-46, RNF-7, Datos personales y privacidad
- Detección: «Borrar» desde Recurrentes solo «termina» la serie, y ninguna vista muestra las terminadas, así que su plantilla (título y pasos) se queda guardada para siempre sin forma de eliminarla. Eso choca con RNF-7, que exige borrar después lo creado en el Hermes real («series … incluidas»). La sección de privacidad no dice cuánto se conservan.
- Estado: resuelta
- Decisión: Borrar una serie desde Recurrentes y terminarla con «Para siempre» eliminan su plantilla de verdad; las copias ya en Terminadas se quedan, sin vínculo (RF-25, RF-35, RF-46, RNF-7, privacidad).

## C-18 · Reabrir un paso reabre la copia
- Categoría: 3
- Severidad: Media
- Dónde: RF-29, RF-41
- Detección: Hoy, volver a pendiente un paso de una tarea completada reabre también la tarea (hermes/taskedit.py:196-198). RF-29 enumera «Deshacer, reabrirla o restaurarla», pero no este camino indirecto. Tampoco se dice si esa copia vuelve como activa, anulando la próxima aparición, o desvinculada.
- Estado: resuelta
- Decisión: Volver a pendiente un paso de una copia completada reabre la copia y se trata como reabrirla (RF-29).

## C-19 · «No me molestes» activo al empezar el día
- Categoría: 3
- Severidad: Baja
- Dónde: Definiciones («Empezar el día»), RF-20, RF-27
- Detección: Con el silencio activo, `tick` sale sin hacer nada (hermes/scheduler.py:38-39). La definición solo contempla que Hermes «no estaba en marcha», no que estuviera en silencio a las 00:00, así que no se define si las copias aparecen a medianoche o al terminar el silencio.
- Estado: resuelta
- Decisión: Con «No me molestes» activo a medianoche las copias aparecen igual; solo se callan los mensajes (RF-68, definición «Empezar el día»).

## C-20 · Estado de la fila de una serie con copia activa
- Categoría: 1
- Severidad: Baja
- Dónde: RF-42
- Detección: No queda claro si una serie de fecha fija con copia activa muestra además su próxima fecha, ni qué muestra «cuándo vuelve» en «desde que se completa» con la copia aún pendiente, cuando no se conoce la fecha.
- Estado: resuelta
- Decisión: Una serie con copia activa muestra «activa desde <fecha>»; en fecha fija, además «vuelve el <fecha>»; en «desde que se completa», «vuelve N días/semanas después de completarla» (RF-42).

## C-21 · Posponer una copia de fecha fija más allá de la siguiente fecha
- Categoría: 3
- Severidad: Baja
- Dónde: RF-40, RF-21
- Detección: Si la copia de «cada lunes» se mueve al martes siguiente (botones «📅 Lunes», «📅 Mañana», «+1 h» o editor), el lunes siguiente RF-21 la marcaría «atrasada» aunque el usuario la pospuso a propósito. No está definido.
- Estado: resuelta
- Decisión: Posponer una copia (botones o editor) no la hace atrasada antes de su nueva fecha (RF-40).

## C-22 · Reanudar en fecha fija con copia activa
- Categoría: 3
- Severidad: Baja
- Dónde: RF-44, RF-45, RF-21
- Detección: Si una serie de fecha fija se pausa con copia activa y durante la pausa pasan fechas de la serie, no se define si al reanudar la copia queda «atrasada», ni cuál es su siguiente fecha (RF-45 solo trata el caso sin copia activa).
- Estado: resuelta
- Decisión: Al reanudar una serie de fecha fija con copia activa, la siguiente sale en la próxima fecha futura de la serie (RF-45).

## C-23 · Campos obligatorios y valores por defecto del formulario «Nueva»
- Categoría: 3
- Severidad: Baja
- Dónde: RF-58, RF-59
- Detección: RF-59 solo valida título y rangos. No se dice qué pasa si no se elige intervalo ni días de la semana, ni qué categoría y urgencia se usan si se dejan vacías.
- Estado: resuelta
- Decisión: El intervalo es obligatorio (y en días de la semana, al menos un día); categoría vacía = sin categoría, como hoy; urgencia por defecto la normal (RF-58, RF-59).

## C-24 · Copias en otras vistas y mensajes
- Categoría: 3
- Severidad: Baja
- Dónde: RF-25, RF-48, RF-31
- Detección: No se define si las copias en Terminadas, en el «Cierre del día», en la «Revisión de la semana», en «Planear mi día» o en «¿Qué sabes de…?» llevan 🔁 y su intervalo, ni si las atrasadas se nombran ahí.
- Estado: resuelta
- Decisión: Las copias llevan 🔁 y su intervalo en todas las vistas y mensajes de pendientes (Cierre del día, Revisión de la semana, Planear mi día, «¿Qué sabes de…?»); en Terminadas solo 🔁 (RF-48).

## C-25 · «Se atenderá como hoy» con el interruptor apagado
- Categoría: 1
- Severidad: Baja
- Dónde: RF-50
- Detección: No se dice qué resultado esperado hay que comprobar: hoy, «cada lunes sacar la basura» depende del modelo (tarea única con fecha, sin fecha o Insistir), así que el criterio de prueba de RF-50 queda abierto.
- Estado: resuelta
- Decisión: Con el interruptor apagado, lo que se comprueba en RF-50 es solo que no se crea ninguna serie.

## Dudas derivadas de la ronda 1
Dudas [NECESITA ACLARACIÓN] que quedaron en la spec al aplicar C-01..C-25. El usuario aceptó las opciones recomendadas.
- D-1 · Voz en casa al editar la copia (RF-39). Decisión: pregunta «¿Solo esta vez o también las próximas?» con el plazo de 2 minutos de RF-65, igual que en la página.
- D-2 · Frase que no es respuesta dentro de los 2 minutos (RF-65). Decisión: Hermes dice que no canceló (o que el cambio quedó solo en la copia) y además atiende la frase como una orden normal.
- D-3 · Insistir en una copia sin hora que aparece después de la hora del resumen (RF-32). Decisión: empieza a insistir desde que aparece.
- D-4 · Cambiar intervalo o modo de una serie sin copias (RF-43). Decisión: se recalcula desde el día de la edición, como al crearla (RF-17); ajustados también RF-57 y la definición «Aparecer».
- D-5 · Copias en Terminadas de una serie eliminada (RF-25, RF-48). Decisión: pierden la 🔁, como cualquier copia sin vínculo.

## Preguntas resueltas en la fase de plan
Preguntas que surgieron al redactar plan.md. El usuario eligió la opción recomendada en todas y decidió guardarlas en la spec (sin cambiar su Estado) y en el plan.
- P1 · Con el resumen apagado, qué pasa con Planear mi día, Correos que esperan respuesta y los avisos de Pagos. Estado: resuelta. Decisión: se siguen mandando a la hora del resumen de RF-62 (RF-69).
- P2 · Cambiar el intervalo o el modo con la fecha recalculada ya pasada (RF-43). Estado: resuelta. Decisión: la copia aparece al momento con fecha de hoy, no atrasada (RF-70; ajustados RF-57 y la definición «Aparecer»).
- P3 · Formulario con la categoría vacía. Estado: resuelta. Decisión: la serie queda en «personal», como una tarea hoy (RF-58 ajustado; sustituye a «sin categoría» de C-23).
- P4 · Copia con hora de aviso que aparece por una acción del usuario después de esa hora. Estado: resuelta. Decisión: no se manda el ⏰ (RF-71; ajustado RF-57).
