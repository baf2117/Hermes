# Spec 002 — Agregar tareas desde su categoría e indicador de carga
Estado: implementada

## Contexto y objetivo
En la vista Tareas, la caja de arriba («Escribe una tarea o una orden…») entrega el texto a
Hermes y el modelo local decide, entre otras cosas, en qué categoría va la tarea. Eso tiene dos
problemas en el uso diario:

1. **La categoría no siempre es la que el usuario quiere.** Si está mirando la tarjeta de
   «casa» y quiere apuntar algo de casa, hoy tiene que escribir en la caja de arriba y confiar
   en que el modelo acierte. Las tarjetas de categoría no permiten agregar nada.
2. **No se sabe si Hermes está trabajando.** El modelo local puede tardar varios segundos; la
   única señal es que «Enviar» se desactiva. No hay nada que diga «estoy en ello», ni nada que lo
   anuncie a un lector de pantalla, y si tarda mucho parece que se colgó.

El objetivo es doble: poder **agregar una tarea desde la tarjeta de su categoría**, con la
categoría fijada por el usuario (el modelo sigue interpretando el resto del texto), y mostrar un
**indicador de carga a nivel de página** mientras Hermes procesa un envío de la caja de arriba o
de una tarjeta, sin bloquear el resto de la página. Es una mejora de la vista Tareas: no cambia
cómo se guardan las tareas ni lo que hacen las demás vistas.

Hoy todas las categorías con tareas que mostrar tienen tarjeta, esté desplegada o minimizada (la
minimizada conserva su cabecera); solo las categorías sin tareas que mostrar no tienen tarjeta.

## Usuarios
- Un único usuario, el dueño de Hermes.
- Sobre todo desde el iPhone, con la página instalada como app (375 px, táctil, a menudo de pie);
  a veces desde la laptop con teclado y ratón.
- Apunta tareas varias veces al día y suele tener a la vista la categoría en la que piensa.

## Historias de usuario
- HU-1. Como usuario que mira una categoría, quiero agregar una tarea desde su tarjeta para que
  quede en esa categoría sin depender de que el modelo la adivine.
- HU-2. Como usuario que acaba de enviar algo a Hermes, quiero ver claramente que lo está
  procesando, si tarda mucho que sigue en ello, y si lo que creó no se ve con el filtro actual,
  para no pensar que se colgó o que no hizo nada, y seguir usando la página mientras tanto.
- HU-3. Como usuario, quiero que si el envío falla no se pierda lo que escribí, para poder
  reintentarlo sin volver a escribirlo.
- HU-4. Como usuario con teclado, lector de pantalla o movimiento reducido, en el teléfono o en
  modo oscuro, quiero que el botón «+», su campo y el indicador de carga funcionen igual de bien
  para mí.

## Definiciones
- **Caja de arriba**: el campo «Escribe una tarea o una orden…» de la vista Tareas con su botón
  «Enviar». No incluye el botón de hablar.
- **Tarjeta de categoría**: el bloque de la vista Tareas, en modo Lista, que agrupa las tareas
  mostradas de una categoría, con su cabecera (punto de color, nombre, número de tareas y
  chevron). La cabecera, al pulsarla, minimiza o despliega la tarjeta, como hoy. Una tarjeta
  minimizada sigue mostrando su cabecera, así que sigue «mostrándose».
- **Categoría configurada**: una categoría que está en la lista de categorías de Ajustes. Puede
  haber tarjetas de categorías no configuradas (por ejemplo, borradas en Ajustes pero que todavía
  tienen tareas).
- **Botón «+»**: el botón nuevo de la cabecera de una tarjeta de categoría para agregar una tarea
  en ella. Es un control distinto del de minimizar/desplegar (no va uno dentro del otro).
- **Campo de categoría**: el campo de texto que se abre dentro de una tarjeta al activar su «+»,
  con sus botones «Enviar» y «Cerrar». Su **formulario** es el campo junto con su botón «Enviar».
- **Envío**: cada vez que el usuario manda un texto a Hermes desde la caja de arriba o desde un
  campo de categoría. Un envío está **en curso** desde que se manda hasta que llega la respuesta
  de Hermes o falla.
- **Fallo**: que la petición de un envío devuelva un error o que se corte la conexión. Tardar
  mucho no es un fallo.
- **Campo de origen**: el campo desde el que se hizo un envío (la caja de arriba o el campo de
  categoría de una categoría concreta). Mientras una categoría tenga su envío en curso, su campo
  de categoría es siempre el mismo campo de origen, aunque se cierre y se vuelva a abrir con su
  «+» (RF-4).
- **Tarea nueva**: una tarea que no existía antes del envío y que el envío crea, también si sale
  de un seguimiento o de un apunte. No lo son los pasos que se añaden a una tarea que ya existía,
  los cambios en tareas existentes ni los recordatorios.
- **Cumplir el filtro**: una tarea cumple el filtro activo (estado y chip de categoría) si ella o
  uno de sus pasos pendientes lo cumple, con la misma regla que usa hoy la lista para mostrarla.
  Para un envío, el filtro que cuenta es el que está activo cuando llega su respuesta, no el que
  había al enviar (RF-33).
- **Orden normal**: un texto que Hermes atiende como lo haría desde la caja de arriba (crear
  tareas, responder una pregunta, ejecutar una orden…), con el mismo resultado.
- **Panel de respuesta**: el panel donde hoy la vista Tareas muestra la respuesta de Hermes a un
  envío de la caja de arriba, con su estilo normal o su estilo de error.
- **Indicador de carga**: la barra de progreso en el borde superior de la página más el texto de
  espera junto al campo de origen (cuando ese campo se muestra).

## Requisitos funcionales

### Agregar desde la categoría
- RF-1 (HU-1): MIENTRAS la vista Tareas esté en modo Lista con un estado de filtro distinto de
  «Terminadas», EL SISTEMA mostrará un botón «+» en la cabecera de cada tarjeta de una categoría
  configurada, tanto desplegada como minimizada.
- RF-2 (HU-1, HU-4): EL SISTEMA dará al botón «+» la etiqueta accesible «Agregar tarea en
  <categoría>» (con el nombre de la categoría de esa tarjeta), lo incluirá en el orden de
  tabulación en el orden visual y lo activará con Enter y con Espacio.
- RF-3 (HU-1): CUANDO se active el botón «+», EL SISTEMA no minimizará ni desplegará la tarjeta;
  y CUANDO se active la cabecera fuera del «+», EL SISTEMA la minimizará o desplegará como hoy.
  Ninguno de los dos controles quedará dentro del otro.
- RF-4 (HU-1, HU-2): CUANDO se active el botón «+» de una tarjeta con su campo cerrado, EL SISTEMA
  abrirá un campo de categoría dentro de esa tarjeta y llevará el foco a él; si la tarjeta está
  minimizada, abrirá el campo sin desplegar su lista de tareas, que seguirá oculta. Si esa
  categoría tiene su envío en curso, el campo que se abre es su mismo campo de origen: mostrará el
  texto enviado y su texto de espera (RF-13, RF-14), quedará bloqueado según RF-29 y no permitirá
  un segundo envío de esa categoría.
- RF-5 (HU-1): CUANDO se pulse Enter o se active «Enviar» en un campo de categoría con texto y sin
  envío en curso, EL SISTEMA hará un envío de ese texto a Hermes, que lo atenderá como una orden
  normal, igual que un texto de la caja de arriba (fecha, hora, urgencia, pasos, órdenes y
  preguntas). El campo de categoría admitirá hasta 500 caracteres, como la caja de arriba.
- RF-6 (HU-1): CUANDO un envío desde un campo de categoría cree tareas nuevas, EL SISTEMA guardará
  cada tarea nueva, y cada uno de sus pasos, en la categoría de esa tarjeta, aunque la
  interpretación del modelo o el propio texto propongan otra categoría o ninguna. La regla fija la
  categoría solo al crearlas: una corrección posterior del usuario (por ejemplo, «mejor ponla en
  trabajo») puede cambiarla como hoy.
- RF-7 (HU-1): SI se pulsa Enter o se activa «Enviar» en un campo de categoría vacío o con solo
  espacios, ENTONCES EL SISTEMA no hará ningún envío ni mostrará el indicador de carga (como hoy en
  la caja de arriba).
- RF-8 (HU-1, HU-4): CUANDO se pulse Escape o se active «Cerrar» en un campo de categoría sin envío
  en curso, EL SISTEMA cerrará el campo sin enviar nada, descartará lo escrito y devolverá el foco
  al botón «+» de esa tarjeta.
- RF-9 (HU-1): MIENTRAS una categoría no tenga tareas que mostrar con el filtro activo, EL SISTEMA
  no mostrará tarjeta para ella (como hoy) y la forma de agregarle una tarea seguirá siendo la caja
  de arriba.
- RF-10 (HU-1, HU-2): CUANDO la vista Tareas se refresque sola con un campo de categoría abierto y
  su tarjeta siga mostrándose con su «+», EL SISTEMA mantendrá el campo abierto, su texto, el foco
  y, si lo hay, su texto de espera.
- RF-11 (HU-1): SI el envío desde un campo de categoría no crea tareas nuevas (por ejemplo, añade
  pasos a una tarea existente, completa o mueve tareas existentes, crea un recordatorio o es una
  pregunta), ENTONCES EL SISTEMA lo atenderá como una orden normal, con el mismo resultado que
  desde la caja de arriba, y no aplicará la categoría de la tarjeta a nada; si el envío crea
  tareas nuevas y además hace otra cosa, la categoría solo se aplicará a las tareas nuevas.
- RF-25 (HU-1): SI una tarjeta es de una categoría no configurada, o el estado del filtro es
  «Terminadas», ENTONCES EL SISTEMA no mostrará el botón «+» en esa tarjeta (en «Terminadas», en
  ninguna).
- RF-26 (HU-1, HU-4): EL SISTEMA mostrará en cada campo de categoría abierto un botón «Enviar» y un
  botón «Cerrar» visibles, cada uno con su etiqueta accesible, para poder enviar y cerrar sin
  teclado físico (el iPhone no tiene Escape).
- RF-27 (HU-1): EL SISTEMA tendrá como máximo un campo de categoría abierto a la vez: CUANDO se
  active el «+» de otra tarjeta, cerrará el campo que estuviera abierto y descartará lo escrito y
  aún no enviado; si ese campo tenía un envío en curso, el envío seguirá y su texto enviado no se
  descartará: su resultado seguirá RF-31 y RF-34.
- RF-28 (HU-1, HU-4): CUANDO se active el botón «+» de una tarjeta con su campo abierto y sin envío
  en curso, EL SISTEMA cerrará el campo, descartará lo escrito y dejará el foco en ese «+».
- RF-29 (HU-1, HU-2): MIENTRAS un campo de origen tenga su envío en curso, EL SISTEMA no permitirá
  editar su texto ni volver a enviarlo; si es un campo de categoría, además Escape, «Cerrar» y su
  «+» no lo cerrarán (solo lo cierran RF-27 y RF-30). La caja de arriba sigue abierta como hoy.
- RF-30 (HU-2, HU-3, HU-4): CUANDO la tarjeta de un campo de categoría abierto deje de mostrarse
  (por un filtro, porque se completa su última tarea, al cambiar a Calendario o a otra vista de la
  página, o porque un refresco ya no la incluye) o siga mostrándose pero pierda su «+» (al pasar
  al estado «Terminadas» o porque su categoría deja de estar configurada), EL SISTEMA cerrará su
  campo y descartará lo escrito y aún no enviado; si el foco estaba dentro del campo, lo llevará a
  la caja de arriba; si había un envío en curso, el envío seguirá y su respuesta o su error irán
  al panel de respuesta (RF-31, RF-34). Minimizar la tarjeta no la deja de mostrar: su campo sigue
  abierto (RF-4).
- RF-31 (HU-3): SI falla un envío desde un campo de categoría que está cerrado (por RF-27 o
  RF-30), ENTONCES EL SISTEMA no volverá a abrir el campo solo, mostrará el error en el panel de
  respuesta (RF-34), guardará el texto enviado mientras la página siga abierta y lo pondrá en el
  campo, ya editable, cuando se vuelva a abrir el «+» de esa misma categoría (también si la tarjeta
  lo recupera después, por ejemplo al salir de «Terminadas» o tras un refresco que la vuelve a
  traer). Además, si en el momento del fallo esa tarjeta no tiene «+» (el estado es «Terminadas»,
  su categoría ya no está configurada o la tarjeta no se muestra), el panel mostrará, junto al
  error, el texto enviado en la línea siguiente como «Texto enviado: «<texto>»» (RF-34), para que
  el usuario pueda copiarlo; el texto se guarda igualmente. No aplica a la excepción de RF-18
  (sesión caducada o Hermes reiniciado).
- RF-32 (HU-1, HU-3): SI al enviar desde un campo de categoría esa categoría ya no está entre las
  configuradas (por ejemplo, se borró en Ajustes con el campo abierto), ENTONCES EL SISTEMA lo
  tratará como un fallo: no creará tareas, mostrará en el panel de respuesta (RF-34) el error «La
  categoría <categoría> ya no existe; usa la caja de arriba.», sin el prefijo «En <categoría>: »
  (el error ya nombra la categoría), y siempre, en la línea siguiente, el texto enviado como «Texto
  enviado: «<texto>»» (RF-34), para que el usuario pueda copiarlo y usarlo en la caja de arriba;
  además, conservará el texto según RF-18 y RF-31. Si la categoría llega vacía o nula, también es
  un fallo y no se crea nada, y el error dice exactamente «Esa categoría ya no existe; usa la caja
  de arriba.».
- RF-33 (HU-1, HU-2): CUANDO un envío desde la caja de arriba o desde un campo de categoría cree al
  menos una tarea nueva que no cumple el filtro activo (estado y chip) que hay cuando llega la
  respuesta, EL SISTEMA mantendrá el filtro y añadirá en el panel de respuesta, después de la
  respuesta de Hermes (y del prefijo «En <categoría>: » si el envío salió de un campo de
  categoría), una línea «No se ve con el filtro actual.», sin repetir la categoría. Si son varias
  las tareas nuevas que no se ven, la línea sale una sola vez. Lo decide la página con la regla de
  «Cumplir el filtro». SI cuando llega la respuesta no se está en la Lista de la vista Tareas (se
  está en Calendario o en otra vista), ENTONCES EL SISTEMA no añadirá la línea.
- RF-35 (HU-1): SI Hermes contesta a un envío desde un campo de categoría con una pregunta que
  espera respuesta (por ejemplo, «¿Para cuándo la dejo?»), ENTONCES EL SISTEMA la mostrará en el
  panel de respuesta (RF-34) y cerrará el campo como en cualquier envío correcto (RF-17); la
  respuesta del usuario se da desde la caja de arriba, sin categoría fija, y lo que salga de ella
  no heredará la categoría de la tarjeta.

### Indicador de carga
- RF-12 (HU-2): MIENTRAS haya al menos un envío en curso, EL SISTEMA mostrará, en cualquier vista
  de la página, una barra de progreso animada que recorre de lado a lado el borde superior de la
  página, y la quitará cuando no quede ninguno.
- RF-13 (HU-2): MIENTRAS un envío esté en curso y su campo de origen se muestre, EL SISTEMA
  mostrará el texto «Hermes está pensando…» junto a ese campo.
- RF-14 (HU-2): CUANDO un envío lleve 20 s en curso, EL SISTEMA cambiará su texto de espera a
  «Sigue pensando…» y lo mantendrá hasta que el envío termine o falle, sin límite de espera.
- RF-15 (HU-2): MIENTRAS haya un envío en curso, EL SISTEMA dejará usar el resto de la página
  (cambiar entre Lista y Calendario, ir a otras vistas, filtrar, minimizar o desplegar tarjetas,
  marcar tareas, abrir el editor y abrir el campo de otra tarjeta según RF-27), permitirá a la vez
  un envío en curso por cada campo de origen distinto (como máximo uno por categoría), cada uno
  con su propio texto de espera y su propio contador de 20 s, y no permitirá un segundo envío
  desde el mismo campo de origen hasta que termine o falle el primero (RF-4, RF-29).
- RF-16 (HU-2, HU-4): CUANDO empiece un envío, EL SISTEMA lo anunciará a los lectores de pantalla
  como un estado (sin mover el foco); CUANDO su texto cambie a «Sigue pensando…», lo anunciará así
  solo si su campo de origen se muestra en ese momento. Marcará como ocupado el formulario del
  campo de origen (el campo y su botón «Enviar») mientras su envío esté en curso, y la barra
  mientras quede algún envío en curso, sin más anuncios. La marca de ocupada que ya tiene la vista
  Tareas mientras carga no cambia.
- RF-17 (HU-2, HU-4): CUANDO un envío termine bien, EL SISTEMA quitará su texto de espera, mostrará
  la respuesta de Hermes en el panel de respuesta (RF-34) y actualizará la vista Tareas; si el
  campo de origen es la caja de arriba, lo vaciará y seguirá abierto; si es un campo de categoría
  abierto, lo cerrará y, solo si el foco estaba dentro del campo, llevará el foco al «+» de esa
  tarjeta, o a la caja de arriba si la tarjeta o su «+» ya no están. Si el foco estaba en otro
  sitio, no lo moverá.
- RF-18 (HU-3): SI un envío falla (la petición devuelve un error o se corta la conexión), ENTONCES
  EL SISTEMA quitará su texto de espera y mostrará el mensaje de error en el panel de respuesta con
  su estilo de error (RF-34); si su campo de origen está abierto (la caja de arriba o un campo de
  categoría abierto), dejará en él el texto enviado, ya editable, para poder reintentarlo con Enter
  o «Enviar»; si es un campo de categoría cerrado, seguirá RF-31. Excepción: SI el error es que la
  sesión caducó o que Hermes se reinició, ENTONCES EL SISTEMA irá a la pantalla de acceso o
  recargará la página como hoy, y ni el texto enviado ni el error se conservarán (tampoco según
  RF-31).
- RF-19 (HU-2): EL SISTEMA activará el indicador de carga solo con los envíos de la caja de arriba
  y de los campos de categoría; el botón de hablar, las demás vistas y los demás botones de la
  página no lo activan y se comportan como hoy.
- RF-34 (HU-2, HU-3): CUANDO llegue la respuesta o el error de un envío, EL SISTEMA sustituirá lo
  que hubiera en el panel de respuesta (como hoy), antepondrá «En <categoría>: » si el envío salió
  de un campo de categoría (salvo en el error de RF-32, que sale sin prefijo) y abrirá el panel si
  estaba cerrado. Cuando el panel muestre un error junto al texto enviado (RF-31, RF-32), irán en
  este orden: el prefijo «En <categoría>: » (si lo lleva), el error y, en la línea siguiente,
  «Texto enviado: «<texto>»». El uso del panel por la voz no cambia.

### Accesibilidad, móvil y modos
- RF-20 (HU-4): SI el dispositivo pide reducir el movimiento, ENTONCES EL SISTEMA mostrará la barra
  de progreso sin desplazamientos ni cambios de escala (solo con cambios de opacidad o quieta),
  como fija el lenguaje visual del proyecto para toda la página.
- RF-21 (HU-4): EL SISTEMA mostrará el botón «+», el campo de categoría con sus botones, la barra y
  el texto de espera en claro y en oscuro con los colores del lenguaje visual del proyecto, con un
  contraste de al menos 4,5:1 en el texto y 3:1 en la barra, el icono «+» y los bordes y el foco de
  los controles.
- RF-22 (HU-4): MIENTRAS la página se muestre en cualquier ancho entre 375 px y 1280 px, EL SISTEMA
  mostrará la cabecera de la tarjeta con su «+», el campo de categoría con sus botones «Enviar» y
  «Cerrar» y el texto de espera sin desplazamiento horizontal de la página ni solapes, con nombres
  de categoría largos cortados sin tapar el «+».
- RF-23 (HU-4): MIENTRAS el puntero principal sea táctil o la página se muestre a 640 px de ancho o
  menos, EL SISTEMA dará al botón «+» y a los botones del campo de categoría un área pulsable de al
  menos 44×44 px; con ratón y por encima de 640 px, de al menos 32 px de alto; en ambos casos sin
  solaparse con el área de minimizar/desplegar, como fija el lenguaje visual del proyecto.
- RF-36 (HU-4): EL SISTEMA mostrará el botón «+» y los botones «Enviar» y «Cerrar» del campo de
  categoría siempre visibles, con ratón o en pantalla táctil, sin que dependan de pasar el ratón
  por encima.

### Interruptor
- RF-24 (HU-1, HU-2): EL SISTEMA mostrará el botón «+», el campo de categoría y el indicador de
  carga siempre que se muestre la vista Tareas, sin un interruptor propio en Ajustes → Funciones.
  Justificación: el «+» y el indicador de carga son una mejora de la vista Tareas, no una función
  nueva, y la vista Tareas ya se puede apagar desde Ajustes. Por eso se cumplen el principio 3 de
  la constitución («Cada función se puede apagar desde Ajustes») y la regla «Siempre» de CLAUDE.md
  («cada función nueva lleva su interruptor en Ajustes → Funciones»), sin ninguna excepción a
  ninguno de los dos. La constitución no cambia.

## Requisitos no funcionales
- RNF-1: El texto escrito en la caja de arriba o en un campo de categoría lo interpreta solo el
  modelo local, como hoy.
- RNF-2: Los envíos desde un campo de categoría pasan por las mismas protecciones de la página que
  los de la caja de arriba (origen de la página y token), sin cambiarlas.
- RNF-3: Textos visibles nuevos permitidos: el «+» del botón, «Hermes está pensando…», «Sigue
  pensando…», «No se ve con el filtro actual.», «La categoría <categoría> ya no existe; usa la caja
  de arriba.», «Esa categoría ya no existe; usa la caja de arriba.», el prefijo «En <categoría>: », la etiqueta «Texto enviado:», la etiqueta accesible «Agregar tarea en
  <categoría>», los botones «Enviar» y «Cerrar» del campo de categoría (con texto o icono) con sus
  etiquetas accesibles y, si hace falta, el texto de ayuda o marcador del campo de categoría, con
  los textos exactos que apruebe el usuario en el plan. Todos en español.
- RNF-4: Sin JS, CSS ni fuentes externas: todo en la propia página, como exige su política de
  seguridad de contenido.
- RNF-5: Las reglas de la categoría (RF-6, RF-11, RF-32, RF-35) tienen tests automáticos que no
  usan la red ni el modelo real: con una interpretación simulada que propone otra categoría, la
  tarea nueva y sus pasos quedan en la de la tarjeta; una tarea nueva que sale de un seguimiento o
  de un apunte también; con una interpretación simulada que no crea tareas nuevas (pasos de una
  tarea existente, cambios en tareas existentes, un recordatorio o una pregunta), el resultado es
  el mismo que desde la caja de arriba y ninguna tarea existente cambia de categoría; con una
  categoría no configurada, el envío falla sin crear tareas; y lo que sale de la respuesta a una
  pregunta de Hermes no recibe la categoría de la tarjeta.
- RNF-6: La interfaz se verifica en local a 375×812 y 1280×800 (y en algún ancho intermedio), en
  claro y en oscuro, con reducir movimiento, revisando la consola y las peticiones fallidas. La
  espera larga (RF-14), los envíos simultáneos (RF-15), el fallo (RF-18, RF-31), la barra en otras
  vistas (RF-12), el cierre del campo con un envío en curso o al perder su «+» (RF-27, RF-30), el
  campo reabierto con su envío en curso (RF-4, RF-29), el foco tras un cierre que no hace el
  usuario (RF-17, RF-30), la línea «No se ve con el filtro actual.» desde la caja de arriba y
  desde una tarjeta, con el filtro que hay al llegar la respuesta y sin la línea fuera de la Lista
  (RF-33), y el error de categoría borrada sin el prefijo «En <categoría>: » y junto al texto
  enviado (RF-32, RF-34) se prueban con una respuesta simulada lenta, con error o que crea
  tareas, sin datos reales.
- RNF-7: Las pruebas automáticas del proyecto siguen en verde.

## Datos personales y privacidad
- Se usan los mismos datos que hoy: el texto que escribe el usuario y las tareas que se crean, que
  se guardan como hoy. No se añaden datos nuevos guardados ni se envían a ningún servicio externo.
- El texto pendiente de un campo de categoría, y el de un envío fallido que se conserva para
  reintentarlo o se muestra en el panel de respuesta (RF-31, RF-32), viven solo en la página abierta y se
  pierden si la página se recarga (RF-18).
- Las capturas y pruebas usan solo datos ficticios.

## Aislamiento entre usuarios o tenants
No aplica: Hermes tiene un único usuario.

## Casos límite
- El modelo propone otra categoría para un texto enviado desde la tarjeta de «casa» (por ejemplo,
  «llamar al médico»): la tarea queda en «casa» (RF-6).
- El texto enviado desde la tarjeta de «casa» nombra otra categoría (por ejemplo, «comprar tóner
  en trabajo»): la tarea queda en «casa» (RF-6).
- El texto pide varios pasos: la tarea nueva y todos sus pasos quedan en la categoría de la
  tarjeta (RF-6).
- Desde una tarjeta se pide añadir pasos a una tarea existente de otra categoría: los pasos no
  reciben la categoría de la tarjeta (RF-11).
- Desde una tarjeta se envía un seguimiento («espero que Juan mande el contrato») o un apunte que
  genera una tarea: la tarea nueva queda en la categoría de la tarjeta (RF-6).
- Desde una tarjeta se crea un recordatorio: no recibe la categoría de la tarjeta (RF-11).
- Después, el usuario dice «mejor ponla en trabajo»: la tarea cambia a «trabajo» como hoy (RF-6).
- Desde una tarjeta se envía una pregunta («¿qué tengo mañana?») o una orden que no crea tareas
  (por ejemplo, completar o mover una tarea existente): Hermes la atiende como desde la caja de
  arriba, la respuesta sale en el panel de respuesta y la categoría de la tarjeta no se aplica a
  nada (RF-11, RF-17).
- Una orden enviada desde una tarjeta crea tareas y además hace otra cosa: solo las tareas nuevas
  reciben la categoría de la tarjeta (RF-6, RF-11).
- Hermes contesta a un envío desde una tarjeta con una pregunta («¿Para cuándo la dejo?» o
  «Responde “sí” para confirmar»): el campo se cierra, se responde desde la caja de arriba y lo que
  salga no hereda la categoría de la tarjeta (RF-35).
- Con el filtro Urgentes, Vencidas o Para hoy se crea desde una tarjeta una tarea que no cumple el
  filtro: el filtro se mantiene y el panel muestra «En <categoría>: » con la respuesta de Hermes y,
  después, «No se ve con el filtro actual.» (RF-33, RF-34).
- Con un filtro de estado o un chip de categoría se crea desde la caja de arriba una tarea que no
  cumple el filtro (por ejemplo, con el chip «casa», el modelo la pone en «trabajo»): el filtro se
  mantiene y, tras la respuesta de Hermes, sale «No se ve con el filtro actual.» (RF-33).
- Un envío crea varias tareas nuevas y varias no cumplen el filtro: la línea «No se ve con el
  filtro actual.» sale una sola vez (RF-33).
- Una tarea nueva no cumple el filtro pero uno de sus pasos pendientes sí: se ve y no sale la
  línea (RF-33).
- Estado «Terminadas»: ninguna tarjeta lleva «+» (RF-25).
- Tarjeta de una categoría no configurada (borrada en Ajustes, con tareas): no lleva «+» (RF-25).
- La categoría se borra en Ajustes con su campo abierto: al enviar sale en el panel de respuesta
  «La categoría <categoría> ya no existe; usa la caja de arriba.», sin el prefijo «En <categoría>: »
  y siempre junto al texto enviado, para copiarlo en la caja de arriba; el texto además se conserva
  según RF-18 y RF-31 (RF-32, RF-34).
- Con un campo abierto se pasa al estado «Terminadas», o un refresco trae su categoría como no
  configurada, y la tarjeta sigue en pantalla sin «+»: el campo se cierra y lo escrito y no
  enviado se pierde; si tenía un envío en curso y falla, el panel muestra el error y, en la línea
  siguiente, «Texto enviado: «<texto>»»; el texto además se guarda y vuelve al campo si la tarjeta
  recupera su «+» (al salir de «Terminadas» o tras un refresco) y se reabre (RF-30, RF-31, RF-34).
- «+» de una tarjeta minimizada: se abre el campo y la lista de tareas sigue oculta (RF-4).
- «+» de una tarjeta con su campo ya abierto: el campo se cierra y se descarta lo escrito; si su
  envío está en curso, no pasa nada (RF-28, RF-29).
- «+» de otra tarjeta con un campo abierto: se cierra el anterior (lo escrito y no enviado se
  pierde) y se abre el nuevo; si el anterior tenía un envío en curso, el envío sigue y su
  resultado sale en el panel de respuesta; si falla, el campo no se reabre solo y su texto vuelve
  al reabrir el «+» de esa categoría (RF-27, RF-31).
- Se vuelve a abrir el «+» de una categoría con su envío en curso: el campo muestra el texto
  enviado y su texto de espera, bloqueado; no se edita, no se reenvía y no se puede hacer un
  segundo envío de esa categoría; si el envío falla con el campo abierto, el texto queda editable
  para reintentarlo; si sale bien, el campo se cierra (RF-4, RF-17, RF-18, RF-29).
- Escape o «Cerrar» con el campo sin envío en curso: se cierra y se descarta lo escrito; con el
  envío en curso, no pasa nada (RF-8, RF-29).
- Intentar escribir en el campo de origen mientras su envío está en curso: no se puede (RF-29).
- Enter o «Enviar» con el campo vacío o con espacios: no pasa nada (RF-7).
- Se escriben o pegan más de 500 caracteres en un campo de categoría: admite hasta 500, como la
  caja de arriba (RF-5).
- La vista se refresca sola mientras se escribe en un campo de categoría o mientras su envío está
  en curso, y la tarjeta sigue con su «+»: el campo, el texto, el foco y el texto de espera se
  mantienen (RF-10).
- Con texto escrito y sin enviar, se cambia de vista o un refresco quita la tarjeta (por ejemplo,
  porque se completó su última tarea en otro dispositivo): el campo se cierra y lo escrito se
  pierde; si el foco estaba en el campo, va a la caja de arriba (RF-30).
- Durante un envío desde una tarjeta, el usuario filtra, completa su última tarea, cambia a
  Calendario o a otra vista, o un refresco la quita: el campo se cierra, el envío sigue, la barra
  se ve en todas las vistas y el resultado sale en el panel de respuesta; si falla, el texto
  vuelve al reabrir el «+» de esa categoría y, si en el momento del fallo la tarjeta no tiene «+»,
  el panel muestra además el error junto al texto enviado (RF-12, RF-30, RF-31).
- Durante un envío se cambia el filtro: la línea «No se ve con el filtro actual.» se decide con el
  filtro que hay al llegar la respuesta; si la respuesta llega con Calendario u otra vista abierta,
  la línea no sale (RF-33).
- Durante un envío desde una tarjeta, el usuario la minimiza: la cabecera se sigue mostrando y el
  campo sigue abierto (RF-30).
- Un envío desde una tarjeta sale bien con el foco en su campo: el campo se cierra y el foco va a
  su «+», o a la caja de arriba si la tarjeta o su «+» ya no están; si el foco estaba en otro
  sitio, no se mueve (RF-17).
- Envíos en curso a la vez desde la caja de arriba y desde una tarjeta: cada campo que se muestre
  tiene su texto de espera, la barra sigue hasta que termina el último y cada respuesta o error
  sustituye a lo que hubiera en el panel de respuesta, con «En <categoría>: » delante si viene de
  una tarjeta (RF-12, RF-15, RF-34).
- Un envío pasa a «Sigue pensando…» con su campo cerrado o desde otra vista: no se anuncia; la
  barra sigue marcada como ocupada mientras quede algún envío en curso (RF-16).
- Respuesta de un envío con el panel de respuesta cerrado: el panel se abre (RF-34).
- Enter o «Enviar» otra vez en el mismo campo con su envío en curso: no se hace un segundo envío
  (RF-15, RF-29).
- Envío que tarda más de 20 s: el texto pasa a «Sigue pensando…» y la barra sigue hasta que
  termine o falle; no hay un límite de espera nuevo y tardar no cuenta como fallo (RF-14).
- La petición devuelve un error o se corta la conexión con un envío en curso: error en el panel de
  respuesta, el texto se conserva y se puede reintentar (RF-18).
- La sesión caduca o Hermes se reinicia con un envío en curso: la página va a la pantalla de
  acceso o se recarga como hoy, y el texto enviado no se conserva (RF-18).
- Envío desde la caja de arriba cuya categoría elegida por el modelo está minimizada: la tarea se
  crea, aunque su tarjeta no se vea desplegada, y no sale la línea de RF-33 (minimizar no es un
  filtro).
- Nombre de categoría largo a 375 px o en un ancho intermedio: se corta sin tapar el «+» ni
  desplazar la página (RF-22).
- Laptop con ratón: el «+», «Enviar» y «Cerrar» se ven sin pasar el ratón por encima (RF-36).
- Ventana de 640 px o menos con ratón: el «+» y los botones del campo tienen zona de 44×44 px
  (RF-23).
- Reducir movimiento activo: la barra no se desplaza (RF-20).
- Pulsar el «+» con el teclado: no minimiza ni despliega la tarjeta (RF-3).

## Fuera de alcance
- La seguridad de la página (comprobación del origen de la página, token, Host, sesiones y acceso
  remoto): no se toca. Los envíos nuevos usan las mismas protecciones que ya existen.
- Conservar el texto enviado o el error cuando la sesión caduca o Hermes se reinicia: la página va
  al acceso o se recarga como hoy (RF-18).
- Mostrar tarjetas vacías para las categorías sin tareas; para ellas se usa la caja de arriba.
- El «+» en el estado «Terminadas» y en las tarjetas de categorías no configuradas (RF-25).
- Que el botón de hablar, Apuntes, Consumo, Historial, En vivo, Ajustes o los demás botones de
  Tareas activen el indicador de carga (la barra se ve en esas vistas solo mientras siga en curso
  un envío de la caja de arriba o de una tarjeta, RF-12, RF-19).
- Responder desde el campo de la tarjeta a una pregunta de Hermes (se responde desde la caja de
  arriba, RF-35).
- Cambiar cómo el modelo interpreta fechas, horas, urgencia y pasos, o cómo se eligen, guardan,
  configuran y colorean las categorías.
- Agregar tareas desde la vista Calendario.
- Un límite de tiempo nuevo para cancelar un envío, o un botón para cancelarlo.
- Un interruptor propio en Ajustes → Funciones para el «+» o el indicador de carga (RF-24).
- Telegram.

## Criterios de finalización
- Cada tarjeta de una categoría configurada, desplegada o minimizada y fuera del estado
  «Terminadas», tiene su «+» accesible y usable con teclado, el «+» no minimiza ni despliega la
  tarjeta, y las demás tarjetas no lo tienen (RF-1 a RF-4, RF-25).
- Las categorías sin tareas que mostrar no tienen tarjeta y se les agrega desde la caja de arriba;
  un refresco automático mantiene el campo abierto, su texto, el foco y el texto de espera
  mientras la tarjeta sigue con su «+»; y solo los envíos de la caja de arriba y de los campos de
  categoría activan el indicador de carga (RF-9, RF-10, RF-19).
- El campo de categoría tiene «Enviar» y «Cerrar» visibles y admite hasta 500 caracteres; Enter
  envía; Escape, «Cerrar» y «+» lo cierran descartando lo escrito sin envío en curso; solo hay uno
  abierto a la vez y como máximo un envío en curso por categoría; al reabrir el «+» de una
  categoría con su envío en curso, el campo sale bloqueado con su texto de espera; durante su
  envío no se edita ni se cierra (salvo RF-27 y RF-30); todo cierre descarta lo escrito y no
  enviado; al perder la tarjeta su «+» el campo se cierra; al terminar bien se cierra y el foco
  va según RF-17 (RF-4, RF-5, RF-7, RF-8, RF-17, RF-26 a RF-30).
- Una tarea nueva enviada desde una tarjeta queda siempre en esa categoría, con sus pasos; lo que
  no es una tarea nueva y las respuestas a preguntas de Hermes no reciben la categoría; una orden o
  pregunta enviada desde una tarjeta se atiende como desde la caja de arriba; una categoría no
  configurada da el error «La categoría <categoría> ya no existe; usa la caja de arriba.», sin el
  prefijo «En <categoría>: » y siempre seguido en el panel de respuesta de «Texto enviado:
  «<texto>»»; y los
  tests de RNF-5 pasan (RF-5, RF-6, RF-11, RF-32, RF-35).
- Mientras se procesa un envío de la caja de arriba o de una tarjeta se ven la barra (en cualquier
  vista) y el texto de espera, que cambia a «Sigue pensando…» a los 20 s; el inicio se anuncia a
  lectores de pantalla y «Sigue pensando…» solo si su campo se muestra; el formulario de origen y
  la barra quedan marcados como ocupados y la página se sigue usando, también con varios envíos a
  la vez desde campos distintos (RF-12 a RF-16).
- Al terminar bien, la caja de arriba se vacía o el campo de categoría se cierra y la respuesta
  sale en el panel de respuesta (con «En <categoría>: » si viene de una tarjeta y, si alguna tarea
  nueva no cumple el filtro que hay al llegar la respuesta, la línea «No se ve con el filtro
  actual.», desde la caja de arriba o desde una tarjeta, solo si se está en la Lista); al fallar,
  el error sale en el panel con su estilo de error y el texto se conserva: en su campo si está
  abierto; si se cerró, se guarda y vuelve al reabrir el «+» de esa categoría y, además, si en el
  momento del fallo la tarjeta no tiene «+», sale en el panel tras el error como «Texto enviado:
  «<texto>»»; salvo con la sesión caducada o Hermes reiniciado (RF-17, RF-18, RF-30, RF-31,
  RF-33, RF-34).
- No hay interruptor propio en Ajustes → Funciones, por ser una mejora de la vista Tareas (RF-24).
- Verificado a 375×812, 1280×800 y algún ancho intermedio, en claro y en oscuro, y con reducir
  movimiento, con los controles visibles sin pasar el ratón y la zona pulsable de 44×44 px a
  640 px o menos (RF-20 a RF-23, RF-33, RF-36, RNF-6). Checkpoint visual aprobado por el usuario.
- La seguridad de la página no cambió y las pruebas automáticas pasan (RNF-2, RNF-7).

## Dudas abiertas

### Del plan (no se deciden aquí)
- Cómo fijar la categoría en el servidor (un dato de categoría en el envío actual o una acción
  propia) sin tocar la seguridad de la página.
- Diseño del «+», del campo con sus botones, de la barra y del texto de espera según la skill
  `sdd-design` y el lenguaje visual del proyecto, con su plan de diseño presentado antes de
  construir. Ojo: la petición pide la barra en verdín, pero el lenguaje visual del proyecto
  (principio 1) prohíbe el acento en barras de progreso; hace falta una excepción aprobada por el
  usuario o otro color.
- Si la barra queda fija arriba de la ventana al desplazar o arriba de la página.
