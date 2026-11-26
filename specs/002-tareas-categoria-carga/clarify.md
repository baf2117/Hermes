# Clarificación — Spec 002

## Ronda 1 (2026-11-26)

Estado de la spec: borrador · Total: 14 detecciones (Alta: 5 · Media: 7 · Baja: 2)

## C-01 · RF-24 choca con el principio 3 de la constitución
- Categoría: 4
- Severidad: Alta
- Dónde: RF-24, Fuera de alcance, Criterios de finalización
- Detección: docs/constitution.md (principio 3) dice «Cada función se puede apagar desde Ajustes», sin excepciones. RF-24 justifica la falta de interruptor solo frente a la regla «Siempre» de CLAUDE.md y no menciona la constitución. La constitución no define si una «mejora de una vista» cuenta como «función», así que la decisión del usuario contradice el texto literal del principio y no queda constancia de que sea una excepción a la constitución ni de cómo se aprueba.
- Estado: resuelta
- Decisión: el «+» y el indicador de carga son una mejora de la vista Tareas, que ya se puede apagar desde Ajustes, no una función nueva; no llevan interruptor y no hay excepción ni al principio 3 de la constitución ni a la regla de CLAUDE.md. Escrito así en RF-24. La constitución no se toca.

## C-02 · Ciclo de vida del campo de categoría sin definir (sigue vigente)
- Categoría: 1
- Severidad: Alta
- Dónde: RF-4, RF-8, RF-17, RF-18, RF-23, Dudas abiertas
- Detección: no está definido: si el campo se cierra o queda abierto tras un envío correcto; si Escape descarta lo escrito; cómo se cierra en el iPhone, que no tiene Escape; si hay botón de enviar visible; qué hace «+» con el campo ya abierto; si puede haber varios campos abiertos a la vez. Sin eso no se pueden verificar RF-8 ni RF-17. RF-18 habla de reintentar «con Enter o “Enviar”» y RF-23 de «los controles del campo de categoría», pero no se sabe si esos controles existen. Además, RF-8 solo cubre Escape «sin envío en curso»: no dice qué pasa con Escape durante un envío.
- Estado: resuelta
- Decisión: el campo lleva botones «Enviar» y «Cerrar» visibles con aria-label; Enter envía; Escape y «Cerrar» cierran y descartan lo escrito; durante un envío Escape no hace nada y el campo no se cierra; «+» con el campo abierto lo cierra y descarta (sin envío en curso); solo un campo abierto a la vez (abrir otro cierra el anterior, que pierde su texto; si tenía un envío en curso, sigue según C-07); al salir bien se cierra; al fallar queda abierto con el texto. RF-4, RF-5, RF-8, RF-17, RF-18, RF-26 a RF-29.

## C-03 · RF-17 «la tarea aparece en su categoría» no se cumple con filtros activos
- Categoría: 2
- Severidad: Alta
- Dónde: RF-17, RF-1, RF-9, Criterios de finalización
- Detección: el «+» aparece en cualquier tarjeta visible, incluidas las de los filtros Urgentes, Vencidas, Para hoy o Terminadas, o con un chip de categoría activo. Una tarea nueva casi nunca cumple esos filtros: por ejemplo, la urgencia por defecto es «media» y no hay fecha. Así que RF-17 («actualizará la vista para que las tareas creadas aparezcan en su categoría») no se puede cumplir sin cambiar el filtro, y la spec no dice si el filtro cambia, si la tarea simplemente no se ve o si hay algún aviso. El caso límite de la caja de arriba con tarjeta «minimizada o filtrada» reconoce el problema, pero solo para la caja de arriba.
- Estado: resuelta
- Decisión: se mantiene el filtro activo; si la tarea creada no cumple el filtro, el panel de respuesta dice «Creada en <categoría>; no se ve con el filtro actual». RF-17 y RF-33.

## C-04 · Tarjetas de categorías que no están en la lista configurada
- Categoría: 3
- Severidad: Alta
- Dónde: RF-6, Contexto, Fuera de alcance («cómo se eligen… las categorías»), Dudas abiertas (categoría borrada en Ajustes)
- Detección: hoy se ven tarjetas de categorías que no están en la lista configurada (por ejemplo, una ya borrada en Ajustes que todavía tienen algunas tareas), y Hermes solo acepta categorías configuradas al crear una tarea. RF-6 obliga a guardar la tarea en la categoría de la tarjeta «aunque…» y el Fuera de alcance dice que no cambia cómo se eligen las categorías. Para esas tarjetas, ambas cosas no pueden ser ciertas a la vez, y la spec no lo resuelve. La duda abierta de «categoría borrada con el campo abierto» es solo una parte de este caso.
- Estado: resuelta
- Decisión: solo llevan «+» las tarjetas de categorías configuradas; si se borra una categoría con su campo abierto, al enviar sale un error en el panel de respuesta y el texto se conserva según C-07. No cambia cómo se eligen ni se configuran las categorías. RF-1, RF-25 y RF-32.

## C-05 · Qué cuenta como «tarea creada» en RF-6 frente a RF-11
- Categoría: 1
- Severidad: Alta
- Dónde: RF-6, RF-11, casos límite, RNF-5
- Detección: no se puede verificar en estos casos: una orden que añade pasos a una tarea existente de otra categoría (crea filas nuevas, pero es «una orden sobre tareas existentes»); un seguimiento («espero que Juan mande el contrato»); un apunte que genera una tarea; un recordatorio. Tampoco está claro qué significa «El modelo no podrá cambiar esa categoría»: si vale solo al crearla o también ante una corrección posterior («mejor ponla en trabajo»).
- Estado: resuelta
- Decisión: la categoría se aplica solo a las tareas nuevas que cree ese envío, incluidas las de un seguimiento o un apunte; no a pasos ni cambios de tareas existentes ni a recordatorios. Una corrección posterior del usuario sí puede cambiarla: la regla solo fija la categoría al crearlas. Definición «Tarea nueva», RF-6 y RF-11.

## C-06 · «+» en el estado «Terminadas» (sigue vigente)
- Categoría: 3
- Severidad: Media
- Dónde: RF-1, Criterios de finalización («que corresponda según RF-1»)
- Detección: sigue marcado [NECESITA ACLARACIÓN]. Las tareas nuevas son pendientes y no aparecerían en esa lista, y el criterio de finalización depende de esta decisión.
- Estado: resuelta
- Decisión: en el estado «Terminadas» no hay «+». RF-1 y RF-25.

## C-07 · Campo abierto o envío en curso cuando la tarjeta deja de verse (sigue vigente y es más amplio)
- Categoría: 3
- Severidad: Media
- Dónde: RF-10, RF-15, casos límite (Calendario, tarjeta que desaparece, categoría borrada)
- Detección: siguen sin definir tres casos ya listados: la tarjeta desaparece; se cambia a Calendario; se borra la categoría. Además, RF-15 permite, durante un envío, cosas que también ocultan o rehacen la tarjeta con su campo abierto: filtrar por estado o por chip de categoría; minimizar o desplegar esa misma tarjeta; completar la última tarea de la tarjeta; cambiar a otra vista. RF-10 solo cubre el refresco automático. No se dice qué pasa con el campo, su texto, su foco, su texto de espera ni dónde va el resultado.
- Estado: resuelta
- Decisión: si la tarjeta deja de verse durante un envío, el envío sigue, la barra se ve en todas las vistas mientras quede algún envío en curso y el resultado va al panel de respuesta; si la tarjeta ya no está, su campo se cierra; si el envío falló, el texto se conserva y vuelve al campo al reabrir el «+» de esa misma categoría. RF-10, RF-12, RF-30 y RF-31.

## C-08 · Escribir en el campo de origen durante el envío (sigue vigente)
- Categoría: 3
- Severidad: Media
- Dónde: RF-15, RF-17, RF-18
- Detección: no se dice si el campo de origen se puede editar mientras su envío está en curso. Si se puede, RF-17 («vaciará su campo») borraría lo escrito después, y RF-18 («dejará el texto enviado») sobrescribiría el texto nuevo o se mezclaría con él.
- Estado: resuelta
- Decisión: durante su envío el campo de origen no se puede editar ni reenviar; el de categoría se cierra si sale bien y queda abierto con el texto si falla; la caja de arriba sigue abierta y se vacía si sale bien. RF-17, RF-18 y RF-29.

## C-09 · «No responde» en RF-18 frente a que no haya un límite de espera nuevo
- Categoría: 2
- Severidad: Media
- Dónde: RF-18, RF-14, caso límite «Envío que tarda más de 20 s», Fuera de alcance
- Detección: RF-18 trata como fallo que Hermes «no responde». Pero la spec también dice que no hay un límite de espera nuevo y que «Sigue pensando…» se mantiene hasta que termine o falle. Sin un límite, no está definido cuándo un envío «no responde» y pasa a ser un fallo, así que esa parte de RF-18 no se puede verificar.
- Estado: resuelta
- Decisión: solo es fallo que la petición devuelva un error o se corte la conexión; no hay límite de espera nuevo y «Sigue pensando…» se mantiene hasta que acabe. Quitado «no responde» de RF-18; definición «Fallo» y RF-14.

## C-10 · Varias respuestas a la vez en un único panel de respuesta
- Categoría: 3
- Severidad: Media
- Dónde: RF-15, RF-17, RF-18, RF-19, caso límite de envíos simultáneos
- Detección: con varios envíos en curso, «cada respuesta o error sale en el panel de respuesta». Pero hay un solo panel, y la voz también lo usa, con su «Entendí: …». No se dice si una respuesta sustituye a la anterior, si un éxito borra un error previo de otro campo ni cómo se sabe a qué campo corresponde cada respuesta. Tampoco qué pasa si el panel está cerrado o si la voz lo está usando.
- Estado: resuelta
- Decisión: cada respuesta o error sustituye a lo que hubiera en el panel, como hoy; si viene de una tarjeta se antepone «En <categoría>: …»; si el panel está cerrado, se abre; el uso del panel por la voz no cambia. RF-34.

## C-11 · Preguntas de seguimiento de Hermes en un envío desde una tarjeta
- Categoría: 3
- Severidad: Media
- Dónde: RF-5, RF-6, RF-11, RF-17
- Detección: Hermes puede contestar a un envío con una pregunta que espera respuesta, como «¿Para cuándo la dejo?» o «Responde “sí” para confirmar». Ni la spec ni sus casos límite dicen desde qué campo se responde, si el campo de la tarjeta queda abierto para eso, ni si la categoría de la tarjeta se aplica a lo que resulte de esa respuesta.
- Estado: resuelta
- Decisión: si Hermes contesta con una pregunta, se responde desde la caja de arriba, sin categoría fija, y lo que salga de esa respuesta no hereda la categoría de la tarjeta. RF-35.

## C-12 · Alcance del indicador al salir de la vista Tareas
- Categoría: 1
- Severidad: Media
- Dónde: RF-12, RF-15, RF-19, Definiciones («Indicador de carga»)
- Detección: RF-15 permite «cambiar de pestaña» durante un envío y RF-12 pone la barra en el borde superior «de la página». No está claro si «pestaña» es la subpestaña Lista/Calendario o otra vista (Apuntes, Ajustes…), ni si la barra sigue visible en otras vistas. RF-19 y el Fuera de alcance excluyen el indicador «en Apuntes, Consumo…», lo que deja abierta la otra lectura.
- Estado: resuelta
- Decisión: la barra se ve en todas las vistas de la página mientras quede algún envío en curso; el indicador solo lo activan los envíos de la caja de arriba o del «+»; el resto del Fuera de alcance no cambia. RF-12, RF-15, RF-19 y Fuera de alcance.

## C-13 · «Marcará como ocupada la zona del campo de origen» es impreciso
- Categoría: 1
- Severidad: Baja
- Dónde: RF-16
- Detección: «la zona del campo de origen» no está definida y no se puede verificar qué elemento queda marcado como ocupado. Tampoco se dice cómo convive con la marca de ocupada que la vista Tareas ya tiene mientras carga.
- Estado: resuelta
- Decisión: se marca como ocupado (aria-busy) el formulario del campo que envió (el campo y su botón «Enviar»); la marca de ocupada que ya tiene la vista Tareas mientras carga no cambia. RF-16.

## C-14 · Detalles de redacción y anchos intermedios
- Categoría: 1
- Severidad: Baja
- Dónde: RF-20, RF-21, RF-22, RF-23
- Detección: RF-20 y RF-21 citan docs/design.md por su nombre de archivo, y la plantilla de spec pide no nombrar archivos. RF-22 y RF-23 solo fijan 375 px y 1280 px, sin decir nada de los anchos intermedios. RF-23 no define qué pasa en una pantalla ancha y táctil, ni en una de 375 px con ratón.
- Estado: resuelta
- Decisión: RF-20 y RF-21 dicen «el lenguaje visual del proyecto»; todo funciona sin desbordes en cualquier ancho entre 375 y 1280 px; el «+» y los botones del campo se ven siempre, con ratón o en pantalla táctil. RF-20 a RF-23 y RF-36.

## Decisiones de la ronda 1
- C-01 · resuelta · mejora de la vista Tareas (que ya se apaga en Ajustes), sin interruptor y sin excepción a la constitución ni a CLAUDE.md (RF-24).
- C-02 · resuelta · campo con «Enviar» y «Cerrar»; Escape/Cerrar/«+» cierran y descartan sin envío en curso; uno abierto a la vez; se cierra al salir bien (RF-26 a RF-29).
- C-03 · resuelta · se mantiene el filtro; aviso «Creada en <categoría>; no se ve con el filtro actual» (RF-33).
- C-04 · resuelta · «+» solo en categorías configuradas; categoría borrada al enviar = error y texto conservado (RF-25, RF-32).
- C-05 · resuelta · la categoría solo se fija al crear tareas nuevas (también de seguimiento o apunte); no pasos de existentes, cambios ni recordatorios; corrección posterior permitida (RF-6, RF-11).
- C-06 · resuelta · sin «+» en «Terminadas» (RF-25).
- C-07 · resuelta · el envío sigue si la tarjeta deja de verse; campo cerrado; texto de un fallo vuelve al reabrir el «+» (RF-30, RF-31).
- C-08 · resuelta · el campo de origen no se edita ni reenvía durante su envío (RF-29).
- C-09 · resuelta · fallo = error de la petición o conexión cortada; sin límite de espera (RF-18).
- C-10 · resuelta · cada respuesta sustituye a la anterior, con «En <categoría>: » si viene de una tarjeta; el panel se abre (RF-34).
- C-11 · resuelta · a una pregunta de Hermes se responde desde la caja de arriba, sin heredar la categoría (RF-35).
- C-12 · resuelta · la barra se ve en todas las vistas mientras quede un envío en curso (RF-12).
- C-13 · resuelta · aria-busy en el formulario del campo que envió (RF-16).
- C-14 · resuelta · sin nombres de archivo; sin desbordes entre 375 y 1280 px; controles siempre visibles (RF-20 a RF-23, RF-36).

## Ronda 2 (2026-11-26)

Estado de la spec: borrador · Total: 15 detecciones (Alta: 3 · Media: 8 · Baja: 4)

Sobre las tres interpretaciones del planner: (a) RF-27 cuadra con C-02, pero falla en sus efectos sobre otros RF (C-15, C-16); (b) RF-30 y RF-4 con tarjeta minimizada cuadra con la definición y con C-07, no se detecta; (c) RF-33 es más estrecha que C-03 (C-20). Todas las HU tienen RF y todos los RF su HU. Ningún RF choca con la constitución; hay un choque con docs/design.md (C-17).

## C-15 · RF-18 contradice RF-27 y RF-31 cuando falla un envío de un campo cerrado por RF-27
- Categoría: 2
- Severidad: Alta
- Dónde: RF-18, RF-27, RF-31
- Detección: RF-18 deja el texto «con el campo de categoría abierto, si era uno y su tarjeta se sigue mostrando». Si RF-27 cerró el campo al abrir otra tarjeta, la tarjeta anterior se sigue mostrando, así que RF-18 obliga a reabrir su campo, lo que choca con «como máximo un campo abierto a la vez» (RF-27) y con RF-31, que guarda el texto hasta reabrir el «+». Además, RF-27 dice «descartará su texto» también con el envío en curso, mientras que RF-31 lo conserva si falla.
- Estado: resuelta
- Decisión: un solo envío en curso por categoría; si falla con el campo cerrado (RF-27, RF-30 o pérdida del «+»), el campo no se reabre solo y el texto enviado vuelve al reabrir el «+» de esa categoría, o sale en el panel junto al error si la tarjeta ya no tiene «+». RF-27 ya no descarta el texto de un envío en curso; RF-18 deja el texto solo en un campo abierto. RF-18, RF-27 y RF-31.

## C-16 · Qué es el «campo de origen» al reabrir el «+» de la misma categoría con su envío en curso
- Categoría: 1
- Severidad: Alta
- Dónde: RF-13, RF-15, RF-29, RF-31, Definiciones («Campo de origen»)
- Detección: tras RF-27 o RF-30, el usuario puede volver a abrir el «+» de esa categoría mientras su envío sigue en curso. No se define si el campo reabierto es el mismo campo de origen, y de eso dependen tres cosas: si muestra el texto de espera (RF-13); si queda bloqueado (RF-29); si permite un segundo envío de esa categoría (RF-15). Tampoco se dice qué pasa si el envío falla con ese campo ya abierto y con texto nuevo, cuando RF-31 «devuelve» el texto al campo.
- Estado: resuelta
- Decisión: el campo de una categoría con su envío en curso es siempre el mismo campo de origen: al reabrir su «+» se muestra con su texto de espera, bloqueado (no se edita ni reenvía), y no permite un segundo envío de esa categoría. Definición «Campo de origen», RF-4, RF-15 y RF-29.

## C-17 · El umbral táctil de RF-23 contradice el lenguaje visual del proyecto
- Categoría: 2
- Severidad: Alta
- Dónde: RF-23, RF-21
- Detección: RF-23 pide 44×44 px solo «con puntero táctil o a 375 px» y 32 px con ratón por encima de 375 px. El lenguaje visual aprobado fija 44×44 px «con puntero táctil o a ≤ 640 px». Entre 376 y 640 px con ratón, la spec y la decisión de diseño ya tomada piden cosas distintas.
- Estado: resuelta
- Decisión: RF-23 se alinea con el lenguaje visual: 44×44 px con puntero táctil o a 640 px o menos; 32 px con ratón por encima de 640 px. Sin excepción nueva.

## C-18 · Tarjeta que se sigue mostrando pero pierde su «+» con el campo abierto
- Categoría: 3
- Severidad: Media
- Dónde: RF-10, RF-25, RF-30, RF-31, RF-32, RF-8
- Detección: hay dos casos en que la tarjeta sigue en pantalla pero, según RF-25, ya no debe llevar «+»: se cambia al estado «Terminadas» y esa categoría tiene tareas terminadas; se borra la categoría en Ajustes y le quedan tareas. En ambos, RF-30 no cierra el campo (la tarjeta no deja de mostrarse) y RF-10 lo mantiene en el refresco, así que queda un campo abierto en una tarjeta sin «+». En ese estado, RF-8 devuelve el foco a un «+» que no existe y RF-31 promete devolver el texto «al reabrir el «+» de esa misma categoría», que ya no se puede abrir.
- Estado: resuelta
- Decisión: si la tarjeta sigue en pantalla pero pierde su «+» (al pasar a «Terminadas» o al borrar la categoría), su campo se cierra como en RF-30; si su envío falla, el panel muestra el error junto al texto enviado. RF-10, RF-30 y RF-31.

## C-19 · No se define cómo se combina el aviso de RF-33 con la respuesta y el prefijo de RF-34
- Categoría: 1
- Severidad: Media
- Dónde: RF-33, RF-34, RNF-3
- Detección: RF-34 sustituye el contenido del panel y antepone «En <categoría>: ». RF-33 muestra en el mismo panel «Creada en <categoría>; no se ve con el filtro actual». Queda sin definir: si el aviso sustituye la respuesta de Hermes o se añade a ella, y en qué orden; si se repite la categoría («En casa: Creada en casa…»); qué se muestra cuando un envío crea varias tareas y solo algunas no cumplen el filtro. Tampoco se define qué es «cumplir el filtro» (hoy una tarea entra en un estado si ella o uno de sus pasos pendientes lo cumple).
- Estado: resuelta
- Decisión: se añade una línea «No se ve con el filtro actual.» después de la respuesta de Hermes (y del prefijo «En <categoría>: »), sin repetir la categoría; una sola línea aunque sean varias tareas; cumplir el filtro = ella o uno de sus pasos pendientes lo cumple, como en la lista. Definición «Cumplir el filtro», RF-33 y RNF-3.

## C-20 · RF-33 limita el aviso a las tarjetas, pero la decisión C-03 no lo limitaba
- Categoría: 2
- Severidad: Media
- Dónde: RF-33, caso límite «Envío desde la caja de arriba cuya categoría… está minimizada o filtrada»
- Detección: la decisión C-03 dice en general «si la tarea creada no cumple el filtro, el panel de respuesta dice…». RF-33 lo aplica solo a los envíos desde una tarjeta, una interpretación que el usuario no confirmó. El caso límite de la caja de arriba no tiene ningún RF que lo respalde ni dice si lleva aviso, así que el comportamiento de la caja de arriba con filtro no se puede verificar.
- Estado: resuelta
- Decisión: el aviso vale para la caja de arriba y para las tarjetas. RF-33 ampliado y casos límite de la caja de arriba con filtro.

## C-21 · Los errores 401 y 403 recargan la página y se pierden el texto y el error
- Categoría: 3
- Severidad: Media
- Dónde: RF-18, RF-31, Definiciones («Fallo»), Datos personales y privacidad
- Detección: hoy un 401 lleva a /login y un 403 (Hermes se reinició) recarga la página. Ambos son «un error de la petición» según la definición de Fallo, pero con la recarga se pierden el texto que RF-18 y RF-31 dicen conservar «en la página abierta» y el error que debería salir en el panel. La spec no dice si esos dos casos son una excepción. Un reinicio de Hermes durante una espera larga (RF-14) es un caso realista.
- Estado: resuelta
- Decisión: con una sesión caducada o un reinicio de Hermes la página va al acceso o se recarga como hoy; es una excepción a RF-18 y RF-31 y el texto no se conserva. No se toca la seguridad de la página. RF-18, RF-31, Privacidad y Fuera de alcance.

## C-22 · El error de RF-32 es un texto visible nuevo que RNF-3 no permite
- Categoría: 2
- Severidad: Media
- Dónde: RF-32, RNF-3
- Detección: RF-32 muestra «un error» en el panel cuando la categoría ya no está configurada, pero RNF-3 enumera los textos visibles nuevos permitidos y ese mensaje no está entre ellos. Tampoco se define su texto, así que no se puede verificar.
- Estado: resuelta
- Decisión: el error dice exactamente «La categoría <categoría> ya no existe; usa la caja de arriba.» y se añade a RNF-3. RF-32 y RNF-3.

## C-23 · Dónde va el foco cuando el campo se cierra sin que el usuario lo cierre
- Categoría: 3
- Severidad: Media
- Dónde: RF-17, RF-30, RF-35, HU-4
- Detección: RF-8 y RF-28 fijan el foco en el «+», y RF-27 lo lleva al campo nuevo (RF-4). En cambio, no se dice adónde va el foco cuando el campo se cierra: al terminar bien (RF-17 y RF-35); cuando un refresco o un filtro quitan la tarjeta (RF-30). En esos casos un usuario de teclado o de lector de pantalla puede perder su posición.
- Estado: resuelta
- Decisión: solo si el foco estaba dentro del campo: si el envío salió bien, va al «+» de esa tarjeta; si la tarjeta o su «+» ya no están, a la caja de arriba. Si el foco estaba en otro sitio, no se mueve. RF-17 y RF-30.

## C-24 · Texto sin enviar cuando RF-30 cierra el campo
- Categoría: 3
- Severidad: Media
- Dónde: RF-30, RF-10, Datos personales y privacidad
- Detección: RF-30 cierra el campo cuando la tarjeta deja de mostrarse, pero solo regula el texto si hay un envío en curso. No dice si se descarta o se conserva lo escrito y aún no enviado cuando el cierre no lo decide el usuario (cambiar de vista, o un refresco que quita la tarjeta porque se completó su última tarea en otro dispositivo).
- Estado: resuelta
- Decisión: lo escrito y aún no enviado se descarta en cualquier cierre, lo haga el usuario o no (cambiar de vista, refresco que quita la tarjeta, abrir otra tarjeta, perder el «+»). RF-27 y RF-30.

## C-25 · RNF-5 pide un test automático del aviso de RF-33, que depende del filtro de la página
- Categoría: 1
- Severidad: Media
- Dónde: RNF-5, RF-33
- Detección: RNF-5 exige que, en tests sin red, «la respuesta incluye el aviso de RF-33». Pero el filtro activo (estado y chip) vive solo en la página, y la spec no dice qué parte decide si una tarea cumple el filtro. Así no se puede saber qué tiene que probar ese test ni sobre qué respuesta.
- Estado: resuelta
- Decisión: lo decide la página con la regla del filtro de la lista; se verifica en la interfaz con Playwright, no con un test sin red. Quitado de RNF-5 y añadido a RNF-6.

## C-26 · Caso límite de RF-33 con chip de categoría que no puede darse
- Categoría: 2
- Severidad: Baja
- Dónde: Casos límite («…o con un chip de categoría, se crea desde una tarjeta una tarea que no cumple el filtro»)
- Detección: con un chip de categoría activo, solo se ve la tarjeta de esa categoría, y la tarea nueva queda en ella (RF-6). Por tanto siempre cumple el chip, y el caso límite describe algo que no puede ocurrir.
- Estado: resuelta
- Decisión: se quita el chip de categoría de ese caso límite; el chip queda solo en el caso de la caja de arriba.

## C-27 · Los criterios de finalización no cubren RF-9, RF-10 y RF-19
- Categoría: 1
- Severidad: Baja
- Dónde: Criterios de finalización
- Detección: ningún criterio cita ni cubre RF-9 (sin tarjeta vacía), RF-10 (el refresco mantiene campo, texto, foco y texto de espera) ni RF-19 (solo estos envíos activan el indicador).
- Estado: resuelta
- Decisión: nuevo criterio de finalización que cubre RF-9, RF-10 y RF-19.

## C-28 · Longitud máxima del campo de categoría sin definir
- Categoría: 3
- Severidad: Baja
- Dónde: RF-5, Definiciones («Campo de categoría»)
- Detección: la caja de arriba limita el texto a 500 caracteres. La spec no dice si el campo de categoría tiene el mismo límite, otro o ninguno, aunque RF-5 pide que se atienda «igual que un texto de la caja de arriba».
- Estado: resuelta
- Decisión: el campo de la tarjeta admite hasta 500 caracteres, como la caja de arriba. RF-5.

## C-29 · Anuncio de «Sigue pensando…» con el campo de origen oculto
- Categoría: 1
- Severidad: Baja
- Dónde: RF-13, RF-14, RF-16
- Detección: RF-13 muestra el texto de espera solo si el campo de origen se muestra, pero RF-16 anuncia el cambio a «Sigue pensando…» sin esa condición. No se sabe si se anuncia cuando el campo está cerrado (RF-27, RF-30) o el usuario está en otra vista, ni cómo se distingue a qué envío corresponde cuando hay varios.
- Estado: resuelta
- Decisión: «Sigue pensando…» solo se anuncia si su campo de origen se muestra; la barra sigue marcada como ocupada (aria-busy) mientras quede algún envío en curso, sin más anuncios. RF-16.

## Decisiones de la ronda 2
- C-15 · resuelta · un envío en curso por categoría; fallo con el campo cerrado: no se reabre solo, el texto vuelve al reabrir el «+» o sale en el panel con el error si no hay «+» (RF-18, RF-27, RF-31).
- C-16 · resuelta · el campo reabierto con su envío en curso es el mismo campo de origen, bloqueado y con su texto de espera (RF-4, RF-15, RF-29).
- C-17 · resuelta · 44×44 px con táctil o a ≤ 640 px; 32 px con ratón por encima de 640 px (RF-23).
- C-18 · resuelta · si la tarjeta pierde su «+», su campo se cierra como en RF-30 (RF-30, RF-31).
- C-19 · resuelta · línea «No se ve con el filtro actual.» tras la respuesta y el prefijo, una sola vez; regla del filtro de la lista (RF-33).
- C-20 · resuelta · el aviso vale también para la caja de arriba (RF-33).
- C-21 · resuelta · sesión caducada o reinicio: la página va al acceso o se recarga y el texto no se conserva; excepción a RF-18 y RF-31.
- C-22 · resuelta · error exacto «La categoría <categoría> ya no existe; usa la caja de arriba.» (RF-32, RNF-3).
  - Nota (pregunta del planner respondida por el usuario): ese error sale sin el prefijo «En <categoría>: », porque ya nombra la categoría; es una excepción a RF-34 (RF-32, RF-34).
  - Nota (pregunta del planner respondida por el usuario): con ese error, el panel de respuesta muestra siempre el error junto al texto enviado, para poder copiarlo y usarlo en la caja de arriba, además de lo que ya dicen RF-18 y RF-31 (RF-32).
- C-23 · resuelta · foco al «+» tras un envío correcto o a la caja de arriba si ya no hay «+», solo si estaba en el campo (RF-17, RF-30).
- C-24 · resuelta · lo escrito y no enviado se descarta en cualquier cierre (RF-27, RF-30).
- C-25 · resuelta · el aviso de filtro se verifica con Playwright, no en RNF-5 (RNF-5, RNF-6).
- C-26 · resuelta · quitado el caso límite imposible del chip de categoría.
- C-27 · resuelta · criterio de finalización para RF-9, RF-10 y RF-19.
- C-28 · resuelta · campo de categoría de hasta 500 caracteres (RF-5).
- C-29 · resuelta · «Sigue pensando…» solo se anuncia con su campo a la vista; barra con aria-busy mientras quede un envío (RF-16).

## Ronda 3 (2026-11-26)

Estado de la spec: borrador · Total: 4 detecciones (Alta: 0 · Media: 2 · Baja: 2)

Interpretaciones del planner: a) bien, cuadra con C-16 y la definición «Campo de origen»; b) detectada en C-30; c) bien, cuadra con C-20; d) bien, justificadas; e) bien, está en la decisión de C-29. Trazabilidad HU↔RF completa. Sin choques con la constitución ni con el lenguaje visual, salvo el verdín (duda del plan).

## C-30 · RF-31 no aclara si el texto se guarda también cuando sale en el panel por no haber «+»
- Categoría: 2
- Severidad: Media
- Dónde: RF-31, criterio de finalización 6 («Al terminar bien…»), decisión C-15
- Detección: la decisión C-15 y el criterio de finalización usan una alternativa: el texto vuelve al reabrir el «+» «o» sale en el panel junto al error si la tarjeta no tiene «+». RF-31, en cambio, conserva el texto siempre y además lo muestra en el panel (interpretación b, sin confirmar). Tampoco se sabe si «en ese momento» es el momento del fallo o el de reabrir el «+». Por eso no se puede verificar qué pasa cuando la tarjeta no tenía «+» al fallar y después lo recupera (por ejemplo, al salir de «Terminadas» o tras un refresco): ¿el texto vuelve al campo o no?
- Estado: resuelta
- Decisión: se confirma la interpretación b: si la tarjeta no tiene «+» en el momento del fallo, el texto sale en el panel junto al error y, además, se guarda mientras la página siga abierta y vuelve al campo al reabrir el «+» de esa categoría (por ejemplo, al salir de «Terminadas» o tras un refresco que lo recupera). «En ese momento» es el momento del fallo. RF-31, casos límite y criterio de finalización (ya sin «o»).

## C-31 · RF-33 no dice qué filtro cuenta si cambia durante el envío o se está en otra vista
- Categoría: 1
- Severidad: Media
- Dónde: RF-33, definición «Cumplir el filtro», RF-15
- Detección: RF-15 deja cambiar el filtro, pasar a Calendario o ir a otra vista mientras hay un envío en curso. RF-33 habla del «filtro activo» sin decir si vale el que había al enviar o el que hay al llegar la respuesta. Tampoco dice si la línea «No se ve con el filtro actual.» sale cuando la respuesta llega con la vista Tareas en Calendario o con otra vista abierta. En esos casos no se puede verificar si la línea debe salir.
- Estado: resuelta
- Decisión: cuenta el filtro activo (estado y chip) que hay cuando llega la respuesta; si en ese momento no se está en la Lista de la vista Tareas (Calendario u otra vista), la línea no sale. RF-33, definición «Cumplir el filtro», caso límite y criterio de finalización.

## C-32 · No está definido cómo sale en el panel el error junto al texto enviado
- Categoría: 1
- Severidad: Baja
- Dónde: RF-31, RF-32, RF-34, RNF-3
- Detección: RF-31 y RF-32 muestran «el error junto al texto enviado», pero no fijan el orden respecto al prefijo «En <categoría>: » (en RF-31) ni si el texto enviado lleva una etiqueta que lo distinga del error. Si lleva etiqueta, es un texto visible nuevo que RNF-3 no incluye.
- Estado: resuelta
- Decisión: en el panel van, en este orden, el prefijo «En <categoría>: » (si lo lleva; el error de RF-32 no lo lleva), el error y, en la línea siguiente, «Texto enviado: «<texto>»». «Texto enviado:» se añade a RNF-3. RF-31, RF-32, RF-34 y RNF-3.

## C-33 · RNF-6 no incluye la verificación en la interfaz de RF-32
- Categoría: 1
- Severidad: Baja
- Dónde: RNF-6, RNF-5, RF-32
- Detección: RNF-5 solo prueba en el servidor que el envío falla sin crear tareas. Lo que se ve en el panel en RF-32 no figura en la lista de RNF-6: el error sin el prefijo «En <categoría>: » y siempre junto al texto enviado. Así, ninguna verificación concreta cubre esa parte, decidida en las dos notas de C-22.
- Estado: resuelta
- Decisión: RNF-6 incluye verificar en la interfaz que el error de categoría borrada (RF-32) sale sin el prefijo y junto al texto enviado.

## Decisiones de la ronda 3
- C-30 · resuelta · sin «+» al fallar: el texto sale en el panel con el error y además se guarda y vuelve al reabrir el «+»; «en ese momento» = el del fallo (RF-31).
- C-31 · resuelta · cuenta el filtro que hay al llegar la respuesta; fuera de la Lista no sale la línea (RF-33, «Cumplir el filtro»).
- C-32 · resuelta · orden en el panel: prefijo (si lo lleva), error y, en la línea siguiente, «Texto enviado: «<texto>»» (RF-31, RF-32, RF-34, RNF-3).
- C-33 · resuelta · RNF-6 verifica el error de RF-32 sin prefijo y junto al texto enviado (RNF-6).

Nota: Cambio durante T2: variante del error de RF-32 para categoría vacía o nula, decidida por el usuario.
