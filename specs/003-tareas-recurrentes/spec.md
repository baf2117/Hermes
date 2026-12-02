# Spec 003 — Tareas recurrentes (y renombrar «repetir» a «Insistir»)
Estado: implementada

## Contexto y objetivo
Hoy Hermes tiene una función que **repite el aviso** de una tarea pendiente cada cierto número de
minutos hasta que se marca como hecha («repítemelo cada 30 min», comando «/repetir», selector «No
se repite / Cada 30 min» en la página, icono 🔁). No hay forma de tener **tareas que vuelvan
solas** al tablero cada cierto tiempo («cada 5 días regar las plantas», «cada lunes y jueves sacar
la basura», «el 1 de cada mes revisar el extintor»): hay que volver a apuntarlas cada vez.

Además, la palabra «repetir» se presta a confusión con esa función nueva. Por eso esta spec tiene
tres partes:

- **Parte A — Insistir.** La función actual pasa a llamarse «Insistir», con el icono 🔔. Solo
  cambian los textos y el icono: funciona igual, se sigue entendiendo como hoy y las tareas que ya
  la tienen siguen insistiendo.
- **Parte B — Tareas recurrentes.** Una tarea recurrente es una **serie** con una **plantilla**
  (título, categoría, urgencia, pasos y opciones) que, cada vez que toca, crea una **copia nueva**
  en el tablero con todos sus pasos pendientes. La copia anterior queda en Terminadas con su fecha,
  como historial. Hay dos modos de contar el tiempo: **desde que se completa** y **fecha fija**.
  Las series se ven y se gestionan en una sección «Recurrentes» de la vista Tareas, y la función
  tiene su interruptor en Ajustes → Funciones.
- **Parte C — Resumen de la mañana apagable.** Cambia una función que ya existe: hoy el resumen de
  la mañana se envía siempre; con esta spec se podrá apagar desde su ajuste, como ya se apagan
  «Cierre del día» y «Revisión de la semana». Las copias sin hora de aviso dependen del resumen
  para darse a conocer, así que, con el resumen apagado, reciben un mensaje propio (RF-55).

Las recurrentes son distintas de las dos funciones que ya existen y que también vuelven con el
tiempo:
- **Hábitos**: algo que se quiere hacer cada día y del que se lleva una racha; no es una tarea del
  tablero, no tiene pasos ni categoría y se marca «hecho hoy».
- **Pagos que se repiten**: cobros con monto (luz, internet, suscripciones) con avisos antes de
  vencer y su página Pagos.
- **Recurrente**: una tarea normal del tablero (con categoría, urgencia y pasos) que vuelve a
  aparecer cada cierto tiempo.

Hermes no debe confundirlas al interpretar una frase (RF-12, RF-13). Para que se distingan a la
vista, cada una tiene su icono: 🔁 solo las recurrentes, 🔔 Insistir, 🌱 los hábitos, y ⏰ sigue
siendo el aviso normal de una tarea.

## Usuarios
- Un único usuario, el dueño de Hermes.
- Usa Hermes por Telegram (texto y notas de voz), por la voz en casa y por la página (sobre todo
  desde el iPhone como app, a 375 px; a veces desde la laptop).
- Tiene tareas domésticas y de mantenimiento que vuelven con regularidad, algunas con pasos.

## Historias de usuario
- HU-1. Como usuario, quiero que la función que me insiste con el aviso se llame «Insistir» y
  tenga su propio icono, para no confundirla con las tareas recurrentes, sin perder lo que ya
  tengo configurado ni la forma de pedirla.
- HU-2. Como usuario, quiero crear una tarea recurrente diciéndolo con mis palabras por Telegram,
  por voz o en la página, con sus pasos y opciones, para no tener que apuntarla cada vez.
- HU-3. Como usuario, quiero elegir por tarea si vuelve contando desde que la completo o en fechas
  fijas del calendario, porque hay tareas de cada tipo.
- HU-4. Como usuario, quiero que cada vez que toque aparezca una copia nueva con sus pasos
  pendientes y que la anterior quede en Terminadas, para tener el historial y no acumular copias.
- HU-5. Como usuario, quiero enterarme cuando una recurrente vuelve (por Telegram y en el resumen
  de la mañana), para no tener que mirar el tablero.
- HU-6. Como usuario, quiero poder cancelar solo esta vez o terminar la serie para siempre, para
  saltarme una vez sin perder la serie.
- HU-7. Como usuario, quiero poder cambiar la copia activa solo esta vez o también para las
  próximas, y editar la plantilla de la serie, para corregirla sin volver a crearla.
- HU-8. Como usuario, quiero ver todas mis series con su intervalo, su modo y cuándo vuelven, y
  poder editarlas, pausarlas o borrarlas, para tenerlas bajo control.
- HU-9. Como usuario, quiero poder apagar las tareas recurrentes desde Ajustes, como cualquier
  otra función.
- HU-10. Como usuario, quiero que Hermes distinga una recurrente de Insistir, de un hábito y de un
  pago, para que cada frase vaya a la función correcta.
- HU-11. Como usuario con teclado o lector de pantalla, en el teléfono o en modo oscuro, quiero
  que la sección Recurrentes, las marcas y las preguntas con botones funcionen igual de bien.
- HU-12. Como usuario, quiero poder apagar el resumen de la mañana, como ya apago el cierre del día
  o la revisión de la semana, sin dejar de enterarme de las recurrentes que vuelven.

## Definiciones
- **Insistir**: la función actual que repite el aviso de una tarea pendiente cada cierto número de
  minutos (o de horas) hasta que se marca como hecha. Antes se llamaba «repetir».
- **Serie (recurrente)**: una tarea que vuelve cada cierto tiempo. Tiene una plantilla, un
  intervalo, un modo y un estado (en curso o en pausa). Terminar una serie («Para siempre», RF-35)
  o borrarla desde Recurrentes (RF-46) la elimina con su plantilla.
- **Plantilla**: lo que se copia en cada aparición: título, categoría, urgencia, lista de pasos y
  las opciones de la serie (hora de aviso, fecha límite relativa e Insistir). No tiene hora límite.
- **Copia**: cada tarea que crea una serie al aparecer, con los pasos de la plantilla todos
  pendientes. Es una tarea normal del tablero que además sabe a qué serie pertenece.
- **Copia sin hora de aviso**: una copia cuya plantilla no tiene hora de aviso. Lleva solo el día,
  sin hora, y no tiene aviso ⏰ propio (RF-18, RF-30).
- **Copia activa**: la copia de una serie que está pendiente. Una serie tiene como máximo una
  (RF-26).
- **Copia más reciente**: la última copia que creó una serie, esté pendiente, completada o
  cancelada.
- **Desvincular una copia**: convertirla en una tarea normal pendiente, sin la marca 🔁 ni vínculo
  con su serie; a partir de ahí se comporta como cualquier tarea (cancelarla o editarla no
  pregunta y completarla no programa nada).
- **Intervalo**: cada cuánto vuelve la serie. Tipos: cada N días (incluye «cada día» y «todos los
  días»), cada N semanas (incluye «cada semana»), uno o varios días de la semana cada N semanas
  (con N = 1: «cada lunes», «lunes y jueves»; con N mayor que 1: «cada 2 semanas los martes»,
  «martes por medio») y un día del mes cada N meses («el 1 de cada mes», «cada 3 meses»).
- **Intervalo legible**: el intervalo dicho en español corto, por ejemplo «cada 5 días», «cada
  semana», «lunes y jueves», «martes cada 2 semanas», «el 1 de cada mes», «el 15 cada 3 meses».
- **Modo desde que se completa**: la siguiente copia aparece N días (o semanas) después del día
  en que se completó la anterior. Solo lo admiten los intervalos cada N días y cada N semanas.
- **Modo fecha fija**: las copias aparecen en fechas del calendario que no dependen de cuándo se
  completó la anterior. Es el único modo de los intervalos de días de la semana y de día del mes.
- **Fecha de la serie**: cada día en que, según su intervalo y su modo, le toca aparecer a una
  copia.
- **Fecha de una copia**: el día que lleva la copia: el día en que le tocaba aparecer (RF-18,
  RF-27), o el que el usuario le ponga después (RF-40).
- **Aparecer**: que la serie cree su copia nueva en el tablero. Ocurre al empezar el día; además,
  la primera copia puede aparecer al crear la serie (RF-17) o al cambiar el intervalo o el modo de
  una serie que aún no tuvo copias (RF-43), y una copia puede aparecer al reanudar la serie
  (RF-45) o al cambiar el intervalo o el modo si la fecha recalculada ya pasó (RF-70).
- **Empezar el día**: las 00:00 de la hora local de la laptop; si Hermes no estaba en marcha a esa
  hora, la primera revisión que haga después (RF-27). «No me molestes» no lo retrasa (RF-68).
- **Copia atrasada**: no hay una etiqueta propia. Una copia pendiente cuya fecha ya pasó sale en la
  lista «Atrasadas» que ya existe, como cualquier tarea, con 🔁 y la fecha en que tocaba (RF-48).
- **Hora del resumen**: la hora configurada del resumen de la mañana; con el resumen apagado, la
  que fija RF-62.
- **Cancelar una copia**: cancelarla por Telegram («/borrar», «cancela…»), por voz en casa, desde
  la caja de arriba, el campo de una tarjeta o el micrófono de la página, o con el botón de borrar
  de la copia en la página, que en una copia cancela y no borra (RF-33).
- **Terminadas**: el estado del filtro de la vista Tareas que muestra las tareas hechas o
  canceladas.

## Requisitos funcionales

### Parte A — Insistir
- RF-1 (HU-1): EL SISTEMA llamará «Insistir» a la función de repetir el aviso en todos sus textos
  visibles y hablados (página, Telegram, voz, ayuda y Ajustes): el selector del editor de tareas
  ofrecerá «No insistir» y opciones del tipo «Insistir cada 30 min», y ningún texto de esta función
  dirá «repetir», «repito», «repite» ni «se repite».
- RF-2 (HU-1): EL SISTEMA mostrará la función Insistir con el icono 🔔 en todos los sitios donde
  hoy usa 🔁 para ella (tarjetas, editor, listas y avisos de Telegram), no usará 🔁 para ella en
  ningún sitio y mantendrá ⏰ como icono del aviso normal de una tarea.
- RF-3 (HU-1): CUANDO llegue el comando «/insistir <tarea> <minutos>», EL SISTEMA hará lo mismo que
  hoy hace «/repetir» (con 0 deja de insistir) y lo mostrará en la ayuda en lugar de «/repetir».
- RF-4 (HU-1): CUANDO llegue el comando «/repetir <tarea> <minutos>», EL SISTEMA lo atenderá
  exactamente igual que «/insistir», como alias.
- RF-5 (HU-1, HU-10): EL SISTEMA seguirá entendiendo como Insistir las frases que hoy repiten el
  aviso («repítemelo cada 30 min», «recuérdamelo cada hora hasta que lo haga») y como dejar de
  insistir las que hoy lo detienen («deja de repetir», «no me lo repitas»), y además entenderá
  «insísteme cada 30 min» y «deja de insistir».
- RF-6 (HU-1): EL SISTEMA mostrará el ajuste del horario de descanso como «No insistir entre», con
  el mismo valor guardado y el mismo efecto que hoy.
- RF-7 (HU-1): CUANDO Hermes arranque con la versión nueva, EL SISTEMA seguirá insistiendo en las
  tareas que ya tenían el aviso repetido, con el mismo intervalo y el mismo horario de descanso,
  sin que el usuario tenga que hacer nada.

### Parte B — Crear una serie
- RF-8 (HU-2): CUANDO el usuario pida por Telegram, por voz o desde la página una tarea con una
  periodicidad de días, semanas, días de la semana o meses (por ejemplo, «cada 5 días regar las
  plantas», «cada lunes y jueves a las 9 sacar la basura», «el 1 de cada mes revisar el extintor,
  con los pasos: …»), EL SISTEMA creará una serie con su plantilla y responderá con el título, el
  intervalo legible, el modo y cuándo aparece la primera copia.
- RF-9 (HU-2): EL SISTEMA admitirá los intervalos cada N días con N de 1 a 365, cada N semanas con
  N de 1 a 52, uno o varios días de la semana cada N semanas con N de 1 a 52 (por ejemplo, «cada
  lunes», «lunes y jueves», «cada 2 semanas los martes», «martes por medio»), y un día del mes del
  1 al 31 cada N meses con N de 1 a 12.
- RF-10 (HU-3): EL SISTEMA guardará en cada serie uno de los dos modos (desde que se completa o
  fecha fija). En los intervalos cada N días y cada N semanas: CUANDO la frase diga el modo (por
  ejemplo, «cada 5 días desde que la haga», «cada 5 días aunque se me pase»), EL SISTEMA usará ese;
  SI no lo dice, ENTONCES usará «desde que se completa». En los intervalos de días de la semana
  (con cualquier N) y de día del mes, EL SISTEMA usará siempre «fecha fija», aunque la frase pida
  otro modo, y la respuesta dirá «fecha fija».
- RF-11 (HU-2): CUANDO la frase incluya pasos, una hora de aviso, una fecha límite relativa («vence
  2 días después de aparecer», de 0 a 30 días) o Insistir («e insísteme cada 30 min»), EL SISTEMA
  los guardará en la plantilla. Todas las opciones son opcionales.
- RF-12 (HU-10): SI la única periodicidad de la frase está en minutos u horas («cada 30 minutos»,
  «cada hora»), ENTONCES EL SISTEMA la tratará como Insistir sobre una tarea normal (como hoy) y no
  creará una serie. CUANDO la frase tenga una periodicidad de días o más y además un Insistir en
  minutos u horas (por ejemplo, «todos los días a las 8 tomar la medicina y repítemelo cada 30
  minutos»), EL SISTEMA creará la serie y guardará ese Insistir como opción de la plantilla
  (RF-11).
- RF-13 (HU-10): EL SISTEMA creará un hábito solo cuando la frase diga «hábito», como hoy, y anotará
  un pago solo con las frases que Pagos ya entiende hoy (por ejemplo, «pagué la luz 345»); cualquier
  otra frase con una periodicidad de días o más será una recurrente, también «todos los días tomar
  la medicina» y «pagar la luz el 5 de cada mes». Las frases que hoy crean un hábito o anotan un
  pago seguirán haciendo lo mismo que hoy.
- RF-14 (HU-2): CUANDO se cree una serie desde el campo de una tarjeta de categoría de la página,
  EL SISTEMA guardará esa categoría en la plantilla, con la misma regla que ya fija la categoría de
  las tareas nuevas creadas desde una tarjeta.
- RF-15 (HU-2): EL SISTEMA permitirá crear una serie desde la página de dos formas: escribiendo la
  frase en la caja de arriba o en el campo de una tarjeta de categoría (como en RF-8), y con un
  botón «Nueva» de la sección Recurrentes que abre el mismo formulario que sirve para editar la
  plantilla (RF-43), vacío.
- RF-16 (HU-2): SI la frase pide una periodicidad que no se entiende (ni directamente ni con las
  equivalencias de RF-63) o que queda fuera de los límites de RF-9 (por ejemplo, «cada 400 días»,
  «cada 0 días», «cada 60 semanas», «cada 13 meses» o «el 35 de cada mes») o una fecha límite
  relativa fuera de 0 a 30 días, ENTONCES EL SISTEMA no creará ni serie ni tarea y responderá qué
  intervalos admite, con un ejemplo. «Dos veces por semana» sin días no es un error: se pregunta
  (RF-64).
- RF-17 (HU-2, HU-3): CUANDO se cree una serie, EL SISTEMA hará aparecer su primera copia así: en
  los intervalos cada N días y cada N semanas, ese mismo día, al crearla; en los de días de la
  semana (con cualquier N) y de día del mes, en la próxima fecha de la serie contando desde ese día
  (incluido): si es ese mismo día, al crearla, y si no, al empezar ese día.

### Parte B — Ciclo de vida de las copias
- RF-18 (HU-4): CUANDO una serie en curso aparezca, EL SISTEMA creará una copia nueva con el
  título, la categoría, la urgencia y el Insistir de la plantilla, con todos los pasos de la
  plantilla pendientes y con fecha el día en que le toca aparecer. Si la plantilla tiene hora de
  aviso, la copia llevará esa hora; si no, llevará solo el día, sin hora, y no tomará la «Hora por
  defecto de una tarea».
- RF-19 (HU-4): SI la plantilla tiene fecha límite relativa de N días, ENTONCES EL SISTEMA pondrá a
  cada copia como fecha límite su fecha más N días; la copia vence al final de ese día límite (la
  plantilla no tiene hora límite), y los avisos de fecha límite funcionan como en cualquier tarea.
- RF-20 (HU-3, HU-4): MIENTRAS una serie esté en modo fecha fija, CUANDO empiece un día que es
  fecha de la serie y la serie no tenga copia activa, EL SISTEMA hará aparecer la copia ese día.
- RF-21 (HU-3, HU-4): MIENTRAS una serie esté en modo fecha fija, SI empieza un día que es fecha de
  la serie y la serie ya tiene copia activa, ENTONCES EL SISTEMA no creará otra ni cambiará la
  copia activa; si su fecha ya pasó, saldrá en «Atrasadas» como cualquier tarea (RF-48).
- RF-22 (HU-3, HU-4): MIENTRAS una serie esté en modo fecha fija, CUANDO su copia activa se
  complete o se cancele «Solo esta vez», EL SISTEMA programará la siguiente copia para la primera
  fecha de la serie posterior al día en que se completó o se canceló.
- RF-23 (HU-3, HU-4): MIENTRAS una serie esté en modo desde que se completa, CUANDO su copia activa
  se complete un día D, EL SISTEMA hará aparecer la siguiente copia al empezar el día D + N días
  (o D + 7·N días si el intervalo es en semanas).
- RF-24 (HU-4): CUANDO se complete una copia, EL SISTEMA lo hará igual que con una tarea normal
  hoy: completar la principal con pasos pendientes los completa también, y completar su último paso
  pendiente completa la principal; en ambos casos cuenta como completar la copia para RF-22 y
  RF-23.
- RF-25 (HU-4): EL SISTEMA dejará cada copia completada o cancelada (también la cancelada con el
  botón de borrar de la página, RF-33) en Terminadas con su fecha, como cualquier tarea, y no la
  cambiará después por nada que pase en su serie (copias nuevas, ediciones de la plantilla o
  pausa), salvo que, si la serie se elimina (RF-35, RF-46), la copia se queda en Terminadas sin
  vínculo con la serie y sin la marca 🔁, como cualquier copia sin vínculo.
- RF-26 (HU-4): EL SISTEMA no tendrá nunca más de una copia activa por serie.
- RF-27 (HU-4): SI Hermes no estaba en marcha cuando le tocaba aparecer a una o varias copias,
  ENTONCES EL SISTEMA, en su primera revisión, creará como máximo una copia por serie, con la fecha
  del día en que le tocaba: en modo fecha fija, la más reciente de las fechas de la serie que se
  pasaron (y, si ya había copia activa, aplicará RF-21 en vez de crearla); en modo desde que se
  completa, la fecha en que tocaba. Si esa fecha es anterior al día de la revisión, la copia sale
  en «Atrasadas» (RF-48).
- RF-28 (HU-3): SI el intervalo es un día del mes que no existe en algún mes (29, 30 o 31), ENTONCES
  EL SISTEMA usará el último día de ese mes. En «cada N meses» sin día dicho, el día es el de la
  creación de la serie (el de su primera copia, RF-17); en «cada N semanas» en modo fecha fija, el
  día de la semana es el de la primera copia; en días de la semana cada N semanas con N mayor que
  1, las semanas se cuentan desde la de la primera copia. Si después se cambia el intervalo o el
  modo, la referencia pasa a ser la de RF-43.
- RF-29 (HU-4): CUANDO se deshaga el completado o la cancelación de una copia (el «Deshacer» de la
  página, reabrirla desde Terminadas o volver a pendiente uno de sus pasos, que la reabre como
  hoy), EL SISTEMA actuará así: SI es la copia más reciente de una serie en curso o en pausa,
  ENTONCES la copia volverá a estar pendiente, como copia activa de su serie, y se anulará la
  próxima aparición que ese completado o esa cancelación había programado; SI su serie ya tiene una
  copia más nueva, o la serie ya no existe (terminada con «Para siempre» o borrada), ENTONCES la
  copia volverá a estar pendiente desvinculada (sin 🔁 ni vínculo con la serie). En ningún caso
  quedarán dos copias activas en la misma serie (RF-26).

### Parte B — Avisos y resumen
- RF-30 (HU-5): CUANDO una copia aparezca al empezar el día, EL SISTEMA no mandará ningún mensaje en
  ese momento; el aviso de la copia será el de su hora de aviso, si la tiene (RF-56). Una copia sin
  hora de aviso no tendrá aviso ⏰ propio: la nombrará el resumen de la mañana (RF-31) o, si el
  resumen está apagado, el mensaje de RF-55.
- RF-31 (HU-5): CUANDO se envíe el resumen de la mañana (como hoy, también si Hermes arrancó después
  de su hora), EL SISTEMA incluirá las copias con fecha de ese día, tengan o no hora de aviso, cada
  una con su título, 🔁 y su intervalo legible; las copias con fecha pasada saldrán solo en la lista
  «Atrasadas» que el resumen ya tiene, con 🔁 y la fecha en que tocaba (RF-48).
- RF-32 (HU-5): MIENTRAS una copia tenga Insistir, EL SISTEMA insistirá como en cualquier tarea con
  ese Insistir, incluido el horario «No insistir entre»: si la copia tiene hora de aviso, a partir
  de esa hora; si no la tiene, a partir de la hora del resumen de su día (con el resumen apagado,
  la del mensaje de RF-55, RF-62); SI una copia sin hora de aviso aparece después de la hora del
  resumen de su día (al crear la serie, RF-17, al reanudarla, RF-45, al cambiar su intervalo o
  modo, RF-43, o en la primera revisión tras arrancar tarde, RF-27), ENTONCES EL SISTEMA empezará a
  insistir desde que aparece.

### Parte B — Cancelar
- RF-33 (HU-6): CUANDO el usuario cancele una copia activa por Telegram, EL SISTEMA no la cancelará
  todavía: preguntará con dos botones, «Solo esta vez» y «Para siempre»; si el usuario no elige, no
  cancelará nada. CUANDO el usuario pulse en la página el botón de borrar de una copia activa, EL
  SISTEMA mostrará, en lugar de la confirmación de borrar de hoy, una pregunta con tres botones,
  «Solo esta vez», «Para siempre» y «No»; con «No» (o al cerrarla, RF-53) no hará nada. En una
  copia, ese botón cancela la copia y nunca la borra: queda en Terminadas (RF-34, RF-35). Las
  tareas que no son copias (también las desvinculadas) mantienen el botón de borrar y su
  confirmación como hoy.
- RF-34 (HU-6): CUANDO el usuario elija «Solo esta vez», EL SISTEMA cancelará la copia (con sus
  pasos pendientes, como hoy), que quedará en Terminadas, y la serie seguirá: en fecha fija, según
  RF-22; en desde que se completa, la cancelación cuenta como completar la copia ese día, y la
  siguiente aparece N días (o 7·N días) después del día en que se canceló (RF-23).
- RF-35 (HU-6): CUANDO el usuario elija «Para siempre» (en Telegram, en la página o con una
  respuesta sin botones, RF-36), EL SISTEMA cancelará la copia que se estaba cancelando (con sus
  pasos pendientes, como hoy), que quedará en Terminadas, y eliminará la serie con su plantilla: no
  creará más copias y la quitará de la sección Recurrentes; la respuesta dirá que la tarea se
  canceló y que la serie terminó. Las copias en Terminadas se quedan, sin vínculo (RF-25). Este
  caso es distinto de borrar la serie desde la sección Recurrentes, que no cancela la copia activa
  sino que la deja pendiente desvinculada (RF-46).
- RF-36 (HU-6): CUANDO el usuario cancele una copia activa por voz en casa, o escribiendo o
  hablando en la caja de arriba, el campo de una tarjeta o el micrófono de la página, EL SISTEMA no
  la cancelará todavía: preguntará «¿Solo esta vez o para siempre?» (en voz, por voz en casa; en
  texto, en la página) y atenderá la respuesta según RF-65, como el botón correspondiente (RF-34 o
  RF-35).
- RF-37 (HU-6, HU-7): CUANDO se añada, se quite, se renombre, se cancele o se borre un paso de una
  copia (no la principal), por cualquier medio, EL SISTEMA lo aplicará solo a esa copia, al
  momento, sin preguntar y sin cambiar la plantilla ni la serie. Los pasos de las próximas copias
  solo se cambian editando la plantilla desde Recurrentes (RF-43).

### Parte B — Editar
- RF-38 (HU-7): CUANDO el usuario guarde desde el editor de la página un cambio en la copia activa
  de su título, categoría, urgencia, Insistir u otro dato de la copia que no sea un paso (RF-37) ni
  la fecha, la hora o la fecha límite (RF-40), EL SISTEMA preguntará antes de guardar con dos
  botones, «Solo esta vez» y «También las próximas»: con «Solo esta vez» cambiará solo la copia;
  con «También las próximas», la copia y la plantilla; si el usuario no elige, no guardará nada.
- RF-39 (HU-7): CUANDO el usuario cambie por Telegram uno de los datos de RF-38 de la copia activa
  (por ejemplo, «mejor ponla en trabajo»), EL SISTEMA aplicará el cambio a la copia y preguntará
  con dos botones, «Solo esta vez» y «También las próximas»; «También las próximas» lo copiará a la
  plantilla; sin respuesta, queda solo en la copia. CUANDO el cambio llegue escrito o hablado desde
  la caja de arriba, el campo de una tarjeta o el micrófono de la página, EL SISTEMA aplicará el
  cambio a la copia y preguntará en texto «¿Solo esta vez o también las próximas?», y atenderá la
  respuesta según RF-65 («También las próximas» lo copiará a la plantilla). CUANDO el cambio llegue
  por voz en casa, EL SISTEMA aplicará el cambio a la copia, preguntará en voz «¿Solo esta vez o
  también las próximas?» y atenderá la respuesta según RF-65, igual que en la página («También las
  próximas» lo copiará a la plantilla).
- RF-40 (HU-7): CUANDO se cambie la fecha, la hora o la fecha límite de una copia, EL SISTEMA lo
  aplicará solo a esa copia, sin preguntar; el intervalo, el modo, la hora de aviso y la fecha
  límite relativa de la serie solo se cambian editando la plantilla (RF-43). CUANDO se posponga una
  copia (con los botones de posponer o con el editor), EL SISTEMA le pondrá la nueva fecha, no la
  mostrará en «Atrasadas» antes de esa fecha y, mientras siga activa, no creará otra copia de su
  serie (RF-21, RF-26).
- RF-41 (HU-7): CUANDO se marque como hecho un paso de una copia, EL SISTEMA lo hará como hoy, sin
  preguntar y sin cambiar la plantilla.

### Parte B — Sección Recurrentes
- RF-42 (HU-8): MIENTRAS el interruptor «Tareas recurrentes» esté encendido, EL SISTEMA mostrará en
  la vista Tareas una sección «Recurrentes» con una fila por cada serie en curso o en pausa, con su
  título, su intervalo legible, su modo («desde que se completa» o «fecha fija») y su estado: «en
  pausa»; si no tiene copia activa, «vuelve el <fecha de su próxima aparición>»; si tiene copia
  activa, «activa desde <fecha de la copia>» y, además, en fecha fija «vuelve el <próxima fecha de
  la serie>» y en desde que se completa «vuelve N días después de completarla» (o «N semanas»).
- RF-43 (HU-7, HU-8): CUANDO el usuario edite la plantilla de una serie desde la sección
  Recurrentes (título, categoría, urgencia, pasos, intervalo, modo, hora de aviso, fecha límite
  relativa e Insistir), EL SISTEMA guardará los cambios para las próximas copias y no cambiará la
  copia activa ni las de Terminadas. SI cambió el intervalo o el modo, ENTONCES EL SISTEMA
  recalculará cuándo vuelve contando desde la última copia: en fecha fija, desde el día en que
  apareció; en desde que se completa, desde el día en que se completó o se canceló «Solo esta vez»
  (si la copia activa sigue pendiente, la siguiente se calcula al completarla). La copia activa no
  pasa a «Atrasadas» por el cambio. SI la serie todavía no tuvo ninguna copia, ENTONCES EL SISTEMA
  recalculará contando desde el día de la edición, como al crearla (RF-17).
- RF-44 (HU-8): CUANDO el usuario pause una serie, EL SISTEMA no creará copias nuevas mientras esté
  en pausa y dejará la copia activa, si la hay, como está.
- RF-45 (HU-8): CUANDO el usuario reanude una serie (o se vuelva a encender el interruptor, RF-50),
  EL SISTEMA no creará copias por las fechas que pasaron en pausa o con el interruptor apagado: en
  fecha fija sin copia activa, la siguiente aparece en la primera fecha de la serie desde ese día
  (incluido); en fecha fija con copia activa, la copia sigue como está y la próxima fecha de la
  serie es la primera posterior a ese día (si al llegar sigue activa, se aplica RF-21); en desde
  que se completa, la siguiente aparece en la fecha que le tocaba según la última copia completada
  o cancelada «Solo esta vez» (también con el interruptor apagado, RF-50) o, si ya pasó, ese mismo
  día.
- RF-46 (HU-8): CUANDO el usuario borre una serie desde la sección Recurrentes, EL SISTEMA pedirá
  confirmación y, si confirma, eliminará la serie con su plantilla (no queda guardada): no creará
  más copias, la quitará de la sección y no cancelará la copia activa, si la hay, sino que la dejará
  pendiente desvinculada (sin 🔁 ni vínculo con la serie). A diferencia de «Para siempre» (RF-35),
  aquí no se está cancelando la copia. Las copias en Terminadas se quedan, sin vínculo (RF-25).
- RF-47 (HU-8): MIENTRAS no haya ninguna serie en curso ni en pausa, EL SISTEMA mostrará en la
  sección un texto que explique cómo crear una, con un ejemplo de frase, y el botón «Nueva»
  (RF-15).
- RF-48 (HU-4, HU-8): MIENTRAS una copia esté activa, EL SISTEMA la mostrará como cualquier tarea en
  todas las vistas y mensajes que listan tareas pendientes (la tarjeta de su categoría, la lista de
  pendientes de Telegram, el resumen de la mañana, «Atrasadas», el Cierre del día, la Revisión de la
  semana, Planear mi día y «¿Qué sabes de…?»), con 🔁 y su intervalo legible («🔁 cada 5 días»).
  No habrá etiqueta «atrasada» propia de las copias: una copia con fecha pasada saldrá solo en la
  lista «Atrasadas», como cualquier tarea, con 🔁 y la fecha en que tocaba. En Terminadas, las
  copias llevarán solo 🔁, sin el intervalo; las de una serie ya eliminada (RF-35, RF-46), y
  cualquier copia sin vínculo, no llevarán 🔁 (RF-25).

### Parte B — Interruptor
- RF-49 (HU-9): EL SISTEMA tendrá un interruptor «Tareas recurrentes» en Ajustes → Funciones,
  encendido por defecto, que se aplica sin reiniciar Hermes.
- RF-50 (HU-9): MIENTRAS el interruptor esté apagado, EL SISTEMA no creará series ni copias nuevas
  (una frase con periodicidad de días o más no creará ninguna serie; de su resultado solo se
  comprueba eso), ocultará la sección Recurrentes y la marca 🔁 de las copias, no las incluirá como
  recurrentes en el resumen ni mandará el mensaje de RF-55, y no preguntará al cancelar o editar
  una copia activa. Las copias siguen vinculadas a su serie: completar una copia cuenta igual que
  con el interruptor encendido y cancelarla cuenta como «Solo esta vez», sin crear la siguiente
  mientras siga apagado. Las series se conservan; al volver a encenderlo, la siguiente se calcula
  desde esas copias según RF-45.

### Hábitos
- RF-51 (HU-10): EL SISTEMA usará para los hábitos el icono 🌱 en todos los sitios donde hoy usa 🔁
  para ellos, de modo que 🔁 identifique solo a las recurrentes; el resto del funcionamiento de los
  hábitos no cambia.

### Accesibilidad, móvil y modos
- RF-52 (HU-11): EL SISTEMA dará a cada control de la sección Recurrentes, de su formulario y de las
  preguntas con botones de la página una etiqueta accesible con el título de la serie o de la tarea
  (por ejemplo, «Pausar serie Regar las plantas»), los incluirá en el orden de tabulación en el
  orden visual y los activará con Enter y con Espacio.
- RF-53 (HU-11): CUANDO la página muestre una pregunta con botones («Solo esta vez» / «Para
  siempre» / «No», «Solo esta vez» / «También las próximas» o la confirmación de borrar una serie)
  o el formulario de la serie, EL SISTEMA llevará el foco a ella, la cerrará sin hacer nada con
  Escape o con un botón «Cerrar», y devolverá el foco al control que la abrió.
- RF-54 (HU-11): MIENTRAS la página se muestre en cualquier ancho entre 375 px y 1280 px, en claro
  o en oscuro, EL SISTEMA mostrará la sección Recurrentes, su formulario, las marcas 🔁, 🔔 y 🌱 y
  las preguntas con botones sin desplazamiento horizontal ni solapes, con un contraste de al menos
  4,5:1 en el texto y 3:1 en los bordes, iconos y foco de los controles, y con un área pulsable de
  al menos 44×44 px a 640 px de ancho o menos o con puntero táctil.

### Parte B — Avisos (añadidos tras la clarificación)
- RF-55 (HU-5, HU-12): MIENTRAS el resumen de la mañana esté apagado, CUANDO llegue la hora del
  resumen (RF-62) (o la primera revisión después, si Hermes no estaba en marcha), EL SISTEMA mandará
  por Telegram un solo mensaje con las copias sin hora de aviso con fecha de ese día, cada una con
  su título, 🔁 y su intervalo legible; si no hay ninguna, no mandará nada.
- RF-56 (HU-5): CUANDO llegue la hora de aviso de una copia, EL SISTEMA mandará el aviso como el de
  cualquier tarea y añadirá 🔁 y el intervalo legible de la serie.
- RF-57 (HU-5): CUANDO una copia aparezca por una acción del usuario (al crear la serie, RF-17, al
  reanudarla, RF-45, o al cambiar el intervalo o el modo de una serie sin copias, RF-43, o con la
  fecha recalculada ya pasada, RF-70), EL SISTEMA no mandará un mensaje aparte por su aparición:
  basta la respuesta o la página; si tiene hora de aviso y esa hora aún no pasó, el aviso de esa
  hora se manda igual (RF-56); si ya pasó, se aplica RF-71.

### Parte B — Formulario de la serie (añadido tras la clarificación)
- RF-58 (HU-2, HU-3, HU-8): EL SISTEMA usará el mismo formulario para crear una serie con «Nueva» y
  para editar su plantilla, con los campos título, categoría, urgencia, pasos, intervalo, modo, hora
  de aviso, fecha límite relativa e Insistir; el modo solo se podrá elegir en los intervalos cada N
  días y cada N semanas (por defecto «desde que se completa») y en los demás se mostrará «fecha fija»
  sin poder cambiarlo. Al crear, la primera copia aparece según RF-17. Si la categoría se deja vacía,
  la serie queda en «personal», como una tarea hoy sin categoría dicha; la urgencia, si no se
  elige, es la normal.
- RF-59 (HU-2, HU-8): SI al guardar el formulario el título está vacío, no se eligió intervalo, el
  intervalo es de días de la semana sin ningún día marcado, o un valor queda fuera de los límites de
  RF-9 o de la fecha límite relativa (0 a 30 días), ENTONCES EL SISTEMA no guardará nada y señalará
  el campo con un texto que diga qué falta o el rango admitido.

### Parte C — Resumen de la mañana apagable
- RF-60 (HU-12): EL SISTEMA permitirá apagar el resumen de la mañana desde su ajuste en Ajustes, de
  la misma forma que hoy se apagan «Cierre del día» y «Revisión de la semana»; seguirá encendido por
  defecto, con su hora por defecto actual, y el cambio se aplicará sin reiniciar Hermes.
- RF-61 (HU-12): MIENTRAS el resumen de la mañana esté apagado, EL SISTEMA no lo enviará, tampoco
  tarde al arrancar; CUANDO se vuelva a encender con una hora, EL SISTEMA lo enviará a esa hora como
  hoy.
- RF-62 (HU-5, HU-12): MIENTRAS el resumen de la mañana esté apagado, EL SISTEMA usará como hora del
  resumen (para el mensaje de RF-55 y el comienzo de Insistir de RF-32) la última hora del resumen
  que estuvo configurada antes de apagarlo o, si nunca se configuró una, la hora por defecto actual
  del resumen.

### Parte B — Frases, preguntas y casos añadidos en la clarificación (ronda 1)
- RF-63 (HU-2): EL SISTEMA entenderá estas frases como estos intervalos: «cada año» como cada 12
  meses (el día, según RF-28), «cada quincena» como cada 2 semanas, «cada dos días» como cada 2
  días, «entre semana» y «de lunes a viernes» como lunes a viernes, «los fines de semana» como
  sábado y domingo, y «<día> por medio» como ese día cada 2 semanas.
- RF-64 (HU-2): CUANDO el usuario pida una recurrente «dos veces por semana» sin decir qué días, EL
  SISTEMA no creará todavía la serie: preguntará qué días y, con los días que diga en su respuesta,
  la creará como intervalo de días de la semana.
- RF-65 (HU-6, HU-7): CUANDO Hermes haga una pregunta sin botones (RF-36 y RF-39, por voz en casa o
  en texto en la página), EL SISTEMA tomará como respuesta la siguiente frase dicha o escrita en el
  mismo medio dentro de los 2 minutos siguientes, sin necesidad de la palabra de activación; SI no
  llega ninguna en ese plazo o la frase no es una respuesta a la pregunta, ENTONCES EL SISTEMA no
  cancelará nada (en una edición, el cambio queda solo en la copia) y lo dirá; si llegó una frase
  que no es respuesta, además la atenderá como una orden normal.
- RF-66 (HU-6): CUANDO el usuario pida cancelar todas sus tareas pendientes (con la confirmación que
  ya pide hoy), EL SISTEMA cancelará las copias activas como «Solo esta vez» (RF-34), sin preguntar
  por cada una, y las series seguirán.
- RF-67 (HU-6, HU-7): SI se pulsa un botón de una pregunta de RF-33, RF-38 o RF-39 (en Telegram o
  en la página) cuando la copia ya se completó o se canceló, ya no es la copia activa de su serie o
  se desvinculó, o la serie está en pausa o ya no existe, ENTONCES EL SISTEMA no hará nada y
  responderá «Esa tarea ya cambió».
- RF-68 (HU-4): MIENTRAS «No me molestes» esté activo al empezar el día, EL SISTEMA hará aparecer
  igual las copias que tocan; solo dejará de mandar los mensajes, como hace hoy con cualquier
  mensaje.

### Decisiones añadidas en la fase de plan (P1 a P4)
- RF-69 (HU-12): MIENTRAS el resumen de la mañana esté apagado, EL SISTEMA seguirá mandando
  «Planear mi día», «Correos que esperan respuesta» y los avisos de Pagos (cada uno con su propio
  interruptor, como hoy) a partir de la hora del resumen de RF-62, igual que si el resumen se
  hubiera enviado; apagar el resumen no los calla ni les cambia la hora.
- RF-70 (HU-7, HU-8): CUANDO el usuario cambie el intervalo o el modo de una serie en curso sin
  copia activa (RF-43), SI la fecha recalculada de la próxima aparición es anterior al día de la
  edición, ENTONCES EL SISTEMA hará aparecer la copia al guardar, con fecha de ese día (no con la
  fecha recalculada), de modo que no salga en «Atrasadas».
- RF-71 (HU-5): SI una copia con hora de aviso aparece por una acción del usuario (al crear la
  serie, RF-17, al reanudarla, RF-45, o al cambiar el intervalo o el modo, RF-43, RF-70) cuando esa
  hora de ese día ya pasó, ENTONCES EL SISTEMA no mandará el aviso ⏰ de esa hora; basta la
  respuesta o la página (RF-57).

## Requisitos no funcionales
- RNF-1: Las frases las interpreta solo el modelo local, como hoy. Las recurrentes no se envían a
  ningún servicio externo.
- RNF-2: Las acciones nuevas de la página pasan por las mismas protecciones que ya existen (origen
  de la página y token), sin cambiarlas. La seguridad de la página y del acceso remoto no se toca.
- RNF-3: Los datos guardados hoy siguen funcionando tras la actualización, sin intervención del
  usuario y sin perder nada: tareas y pasos (pendientes y terminados), Insistir con su intervalo y su
  horario de descanso, hábitos con sus rachas, pagos y la hora del resumen de la mañana, que sigue
  encendido con la hora que tenía. El cambio de formato de los datos (series, plantillas y vínculo
  de cada copia con su serie) está aprobado en principio por el usuario; el plan detalla cómo se
  hace de forma compatible con la base actual.
- RNF-4: La lógica de fechas y del ciclo de vida tiene tests automáticos sin red ni modelo real:
  cada tipo de intervalo en los dos modos que admite (también días de la semana cada N semanas), el
  modo por defecto, la primera copia de cada tipo, los días 29 a 31, varias fechas pasadas con
  Hermes apagado (copia con la fecha en que tocaba), la copia con fecha pasada en «Atrasadas»,
  posponer una copia, completar con pasos pendientes y por el último paso, reabrir un paso, cancelar
  solo esta vez (en los dos modos) y para siempre (copia cancelada y serie eliminada), el botón de
  borrar de una copia (cancela, no borra), cancelar todas las pendientes, los botones pulsados
  tarde, borrar la serie desde Recurrentes (plantilla eliminada y copia activa desvinculada),
  deshacer en la copia más reciente y en una anterior, pausar y reanudar (con y sin copia activa),
  cambiar intervalo o modo (también en una serie sin copias), las copias en Terminadas de una serie
  eliminada (sin 🔁), el interruptor (también completar o cancelar con él apagado), «No me
  molestes» a medianoche, los avisos con y sin hora, Insistir en una copia sin hora (también si
  aparece después de la hora del resumen), el resumen apagado (sin resumen, mensaje propio y su
  hora), las preguntas sin botones con su plazo de 2 minutos (también una frase que no es
  respuesta, que se atiende como orden normal), los pasos de una copia, el formulario (campos obligatorios y valores por defecto), las
  equivalencias de RF-63 y los límites (1 a 365 días, 1 a 52 semanas, 1 a 12 meses, día 1 a 31,
  fecha límite relativa 0 a 30); y también el alias «/repetir», las frases de RF-5 y que las tareas
  con Insistir guardadas antes sigan insistiendo.
- RNF-5: Las frases de prueba del modelo real del proyecto incluyen casos de recurrente, Insistir,
  hábito y pago, al menos 4 de cada uno, incluidos los casos límite de clasificación de esta spec
  («todos los días tomar la medicina», «pagar la luz el 5 de cada mes», «nuevo hábito: …», «pagué
  la luz 345», «cada hora …», «todos los días a las 8 … y repítemelo cada 30 minutos», «cada
  quincena …», «martes por medio …», «dos veces por semana …»).
- RNF-6: La interfaz se verifica en local a 375×812 y 1280×800, en claro y en oscuro, con teclado,
  revisando la consola y las peticiones fallidas. Antes de construir la sección Recurrentes y su
  formulario se presenta su plan de diseño al usuario, según el lenguaje visual del proyecto.
- RNF-7: Las pruebas en el Hermes real usan solo textos neutros con la marca «SPEC003» y sin verbos
  de acción, y lo creado se borra después desde la página: primero se borran las series desde
  Recurrentes (lo que elimina su plantilla) y después, con su botón de borrar, las copias, ya
  desvinculadas.
- RNF-8: Textos visibles y hablados en español. Sin JS, CSS ni fuentes externas.
- RNF-9: Las pruebas automáticas del proyecto siguen en verde.

## Datos personales y privacidad
- Se guardan los mismos tipos de datos que hoy (títulos de tareas, pasos, categorías, fechas) más
  la serie con su plantilla, su intervalo, su modo, su estado y el vínculo de cada copia con su
  serie, y la última hora del resumen de la mañana cuando está apagado (RF-62). Todo se guarda en
  local, en la base de Hermes.
- Una serie y su plantilla (título y pasos) se conservan solo mientras la serie está en curso o en
  pausa: al terminarla con «Para siempre» o borrarla desde Recurrentes se eliminan. Las copias que
  ya estaban en Terminadas se quedan como cualquier tarea terminada, sin vínculo con la serie, y se
  pueden borrar como cualquier tarea.
- Las recurrentes no se envían a ningún servicio externo ni se sincronizan con Google Calendar.
  Los avisos por Telegram incluyen el título, como los de cualquier tarea hoy.
- Las pruebas automáticas y las capturas usan solo datos ficticios.

## Aislamiento entre usuarios o tenants
No aplica: Hermes tiene un único usuario.

## Casos límite
- «Recuérdame tomar la medicina cada 30 minutos hasta que la tome»: es Insistir sobre una tarea
  normal, no una serie (RF-12).
- «Cada hora revisar el horno»: Insistir, no serie (RF-12).
- «Todos los días a las 8 tomar la medicina y repítemelo cada 30 minutos»: serie cada 1 día con
  hora de aviso 8:00 e Insistir cada 30 min en la plantilla (RF-12, RF-11).
- «Nuevo hábito: leer a las 9 de la noche»: sigue siendo un hábito (RF-13).
- «Pagué la luz 345»: sigue anotando el pago (RF-13).
- «Todos los días tomar la medicina»: recurrente cada 1 día, desde que se completa (RF-13, RF-10).
- «Pagar la luz el 5 de cada mes»: recurrente el 5 de cada mes, fecha fija; no crea un pago
  (RF-13, RF-10).
- «Cada 400 días», «cada 0 días», «cada 60 semanas», «cada 13 meses» o «el 35 de cada mes»: no se
  crea nada y Hermes explica qué admite (RF-16). «Cada 365 días», «cada 52 semanas» y «cada 12
  meses» sí se admiten (RF-9).
- «Cada año revisar el seguro» dicho el 10 de marzo: cada 12 meses, el día 10 (RF-63, RF-28).
- «Cada quincena»: cada 2 semanas; «cada dos días»: cada 2 días; «entre semana» o «de lunes a
  viernes»: lunes a viernes; «los fines de semana»: sábado y domingo (RF-63).
- «Cada 2 semanas los martes» (o «martes por medio») dicho un viernes: fecha fija; la primera copia
  aparece al empezar el martes siguiente y después cada 2 semanas desde esa semana (RF-9, RF-17,
  RF-28, RF-63).
- «Dos veces por semana ir al gimnasio»: Hermes pregunta qué días y crea la serie con los que se
  digan (RF-64).
- «Vence 31 días después de aparecer»: no se crea nada y Hermes explica el rango (RF-16). «Vence el
  mismo día» (0 días) sí se admite (RF-11).
- Copia sin hora de aviso con fecha límite relativa 0: vence al final de su día, así que no avisa
  de vencida al aparecer a medianoche (RF-19, RF-30).
- Copia sin hora de aviso: lleva solo el día, no toma la «Hora por defecto de una tarea» y no manda
  aviso ⏰; la nombra el resumen (RF-18, RF-30, RF-31).
- Copia sin hora de aviso con Insistir y resumen a las 7:30: empieza a insistir a las 7:30, salvo
  en el horario «No insistir entre» (RF-32).
- Serie «cada día» sin hora de aviso y con Insistir, creada a las 18:00 con el resumen a las 7:30
  (o Hermes arranca a las 11:00): la copia empieza a insistir desde que aparece, salvo en el
  horario «No insistir entre» (RF-32).
- «Cada lunes desde que la haga»: se crea en fecha fija y la respuesta dice «fecha fija» (RF-10).
- «Cada 5 días regar las plantas» sin decir el modo: desde que se completa; la primera copia
  aparece hoy (RF-10, RF-17).
- «Cada lunes sacar la basura» dicho un lunes: la primera copia aparece ese mismo lunes; dicho un
  martes, aparece al empezar el lunes siguiente (RF-17).
- «Cada 3 meses revisar el filtro» dicho el 31 de enero: la primera copia aparece hoy; la siguiente
  en fecha fija el 30 de abril (RF-17, RF-28).
- «El 31 de cada mes»: en febrero aparece el 28 (o el 29) y en abril el 30 (RF-28).
- Serie «cada lunes» en fecha fija; la copia del lunes sigue pendiente el lunes siguiente: no se
  crea otra; la copia sale en «Atrasadas» con 🔁 y la fecha en que tocaba, sin otra etiqueta; si se
  completa el miércoles, la siguiente aparece el lunes que viene (RF-21, RF-22, RF-48).
- La copia con fecha pasada se completa un lunes que es fecha de la serie: ese lunes ya lo cubrió
  esa copia; la siguiente aparece el lunes siguiente (RF-22).
- La copia de «cada lunes» se pospone al martes de la semana siguiente: el lunes siguiente no se
  crea otra ni sale en «Atrasadas»; sale en «Atrasadas» solo si pasa el martes sin completarla
  (RF-40, RF-21).
- Serie «cada 5 días» desde que se completa; la copia se completa con 3 días de retraso: la
  siguiente aparece 5 días después de completarla (RF-23).
- Serie «cada 5 días» desde que se completa; la copia se cancela «Solo esta vez» el día 10: la
  siguiente aparece el día 15 (RF-34).
- Se completa el último paso pendiente de una copia: la copia se completa y cuenta para la
  siguiente (RF-24).
- Se completa la copia con pasos pendientes: se completan también, como hoy (RF-24).
- Se vuelve a pendiente un paso de la copia más reciente, ya completada: la copia se reabre como
  activa y se anula la siguiente aparición programada (RF-29).
- La laptop estuvo apagada tres lunes seguidos con una serie «cada lunes» sin copia activa: al
  arrancar se crea una sola copia, con la fecha del último lunes, que sale en «Atrasadas» si ese
  lunes no es hoy (RF-27, RF-48).
- La laptop estuvo apagada y la serie ya tenía copia activa: no se crea otra; la copia sigue igual
  y, si su fecha pasó, sale en «Atrasadas» (RF-21, RF-27).
- Hermes arranca a las 11:00 con el resumen configurado a las 7:00: las copias del día aparecen en
  esa primera revisión y el resumen, que sale tarde como hoy, las incluye (RF-27, RF-31).
- «No me molestes» activo a medianoche: las copias aparecen igual; solo se callan los mensajes
  (RF-68).
- Se apaga el resumen de la mañana: no se envía, tampoco tarde al arrancar; al encenderlo con una
  hora vuelve a enviarse a esa hora (RF-60, RF-61).
- Copia sin hora de aviso con el resumen apagado, que estaba a las 7:30 antes de apagarlo: sale un
  mensaje propio a las 7:30; con varias copias, un solo mensaje; sin copias, ninguno (RF-55,
  RF-62).
- Resumen apagado sin que nunca se haya configurado una hora: el mensaje propio sale a la hora por
  defecto actual del resumen (RF-62).
- Copia con hora de aviso a las 18:00: a medianoche no hay mensaje, el resumen la nombra y a las
  18:00 llega su aviso con 🔁 y el intervalo (RF-30, RF-31, RF-56).
- Se crea una serie «cada 5 días» por Telegram: la primera copia aparece al crearla y no llega un
  mensaje aparte, solo la respuesta (RF-17, RF-57).
- Se edita la plantilla con una copia activa: la copia no cambia; la siguiente sale con los cambios
  (RF-43).
- Se cambia una serie de «cada 5 días» a «cada 7 días» desde que se completa, con la última copia
  completada el día 10: la siguiente aparece el día 17 (RF-43).
- Se cambia la fecha de la copia activa: solo esa copia; la serie no cambia (RF-40).
- Se añade, se quita o se renombra un paso de la copia activa (en el editor de la página o por
  Telegram): solo cambia la copia, al momento y sin preguntar; la plantilla no cambia (RF-37).
- Se renombra la copia activa por Telegram y no se pulsa ningún botón: queda renombrada solo la
  copia (RF-39).
- Se escribe «mejor ponla en trabajo» en la caja de arriba sobre una copia: se cambia la copia y
  Hermes pregunta en texto «¿Solo esta vez o también las próximas?»; sin respuesta en 2 minutos,
  queda solo en la copia y lo dice (RF-39, RF-65).
- Se renombra la copia activa por voz en casa: se cambia la copia y Hermes pregunta en voz «¿Solo
  esta vez o también las próximas?»; con «también las próximas» dentro de 2 minutos pasa también a
  la plantilla; sin respuesta, queda solo en la copia y lo dice (RF-39, RF-65).
- Tras «¿Solo esta vez o para siempre?», se dice «apunta comprar pan» dentro de los 2 minutos:
  Hermes dice que no canceló nada y además apunta la tarea como una orden normal (RF-65).
- Se cancela una copia por voz en casa o desde la caja de la página y no se contesta en 2 minutos a
  «¿Solo esta vez o para siempre?» (o la respuesta no lo es): no se cancela nada y Hermes lo dice
  (RF-36, RF-65).
- Se responde «solo esta vez» 1 minuto después sin decir la palabra de activación: cuenta como
  respuesta (RF-65).
- «Cancela todas mis pendientes» con copias activas: tras la confirmación de hoy, las copias se
  cancelan como «Solo esta vez» y las series siguen (RF-66).
- Se pulsa «Para siempre» en Telegram cuando la copia ya se completó (o la serie está en pausa o ya
  no existe): no se hace nada y Hermes responde «Esa tarea ya cambió» (RF-67).
- Se cancela un paso de una copia: no pregunta nada (RF-37).
- Se pulsa el botón de borrar de una copia en la página: sale «Solo esta vez / Para siempre / No»
  en lugar de la confirmación de hoy; con «No» o Escape no pasa nada y el foco vuelve al botón de
  borrar (RF-33, RF-53).
- Se pulsa el botón de borrar de una tarea normal (o de una copia desvinculada): sale la
  confirmación de borrar de hoy (RF-33).
- Se elige «Solo esta vez» desde el botón de borrar de una copia: la copia se cancela y queda en
  Terminadas; no se borra (RF-33, RF-34, RF-25).
- Se elige «Para siempre» al cancelar una copia (en Telegram, en la página o por voz): la copia se
  cancela y va a Terminadas, y la serie se elimina y sale de Recurrentes (RF-35).
- Se deshace la cancelación de una copia cancelada con «Para siempre»: la copia vuelve pendiente
  como tarea normal, sin 🔁; la serie ya no existe (RF-29, RF-35).
- Se borra una serie con copia activa desde Recurrentes: pide confirmación; la serie y su plantilla
  se eliminan, la copia activa sigue pendiente como tarea normal, sin 🔁, y las copias en Terminadas
  se quedan sin vínculo y sin 🔁 (RF-46, RF-25, RF-48).
- Se cambia a «cada lunes» una serie «el 1 de cada mes» creada el día 20, que aún no tuvo copias,
  y la edición se hace un lunes: la primera copia aparece ese mismo lunes, al guardar; hecha un
  martes, aparece al empezar el lunes siguiente (RF-43, RF-17).
- Se deshace el completado de la copia más reciente de una serie «cada 5 días»: vuelve a estar
  pendiente y la siguiente que se había programado se anula (RF-29).
- Se reabre una copia cancelada cuando ya existe una copia más nueva: vuelve como tarea normal
  pendiente, sin 🔁; la copia activa de la serie sigue siendo la nueva (RF-29, RF-26).
- Se reabre una copia de una serie ya eliminada: vuelve como tarea normal pendiente, sin 🔁
  (RF-29).
- Se pausa una serie con copia activa: la copia se queda; no salen copias nuevas (RF-44).
- Se reanuda una serie de fecha fija tras varias fechas en pausa: no se crean copias por esas
  fechas; sin copia activa, la siguiente es la primera fecha desde ese día (RF-45).
- Se reanuda una serie «cada lunes» con copia activa un miércoles: la copia sigue igual y la próxima
  fecha de la serie es el lunes siguiente (RF-45).
- En Recurrentes, una serie «cada lunes» con copia activa del día 3 muestra «activa desde el 3» y
  «vuelve el 10»; una «cada 5 días» desde que se completa con copia activa muestra «activa desde …»
  y «vuelve 5 días después de completarla» (RF-42).
- Se apaga el interruptor con copias activas: se quedan sin 🔁 y no preguntan; si se completa una,
  no sale la siguiente; al encenderlo, la marca vuelve y la siguiente se calcula desde ese
  completado (RF-50, RF-45).
- Con el interruptor apagado se dice «cada lunes sacar la basura»: no se crea ninguna serie (RF-50).
- En el formulario «Nueva» se elige «el 1 de cada mes»: el modo queda en «fecha fija» sin poder
  cambiarlo (RF-58). Con «cada 400 días», sin intervalo o con días de la semana sin ningún día no se
  guarda y se señala el campo (RF-59). Con la categoría vacía, la serie queda en «personal»; sin
  elegir urgencia, normal (RF-58).
- Una tarea con el aviso repetido antes de la actualización: sigue insistiendo igual, ahora con el
  icono 🔔 y los textos de Insistir (RF-7, RF-2).
- Una tarea con aviso normal: sigue con ⏰ (RF-2).
- «/repetir 3 30» tras la actualización: funciona como «/insistir 3 30» (RF-4).
- Serie creada desde la tarjeta de «casa» con una frase que el modelo pondría en otra categoría: la
  plantilla queda en «casa» (RF-14).
- Copia de una serie con Insistir y hora de aviso a las 21:00, con «No insistir entre» 20:00-10:30:
  avisa a su hora como hoy y no insiste en ese horario (RF-32).
- Una copia activa sale en el Cierre del día o en Planear mi día: con 🔁 y su intervalo; en
  Terminadas, solo con 🔁 (RF-48).
- Resumen apagado, que estaba a las 7:30: «Planear mi día», «Correos que esperan respuesta» y los
  avisos de Pagos salen a partir de las 7:30, como con el resumen encendido; si alguno tiene su
  interruptor apagado, no sale, como hoy (RF-69, RF-62).
- Serie «cada 5 días» desde que se completa, con la última copia completada el día 10 y sin copia
  activa, cambiada el día 20 a «cada 7 días»: la fecha recalculada (17) ya pasó, así que la copia
  aparece al guardar con fecha del 20 y no sale en «Atrasadas» (RF-70, RF-43).
- Serie con copia activa a la que se cambia el intervalo: no aparece ninguna copia nueva al guardar
  (RF-43, RF-26); RF-70 no aplica.
- Serie «cada día a las 9» creada a las 18:00: la primera copia aparece al crearla, con hora 9:00,
  y no llega el aviso ⏰ de las 9:00; basta la respuesta (RF-71, RF-17, RF-57).
- Serie «cada día a las 20:00» creada a las 18:00: la primera copia aparece al crearla y a las 20:00
  llega su aviso ⏰ con 🔁 (RF-57, RF-56).
- Se reanuda a las 18:00 una serie «a las 9» y la copia aparece ese día: no se manda el ⏰ de las
  9:00 (RF-71, RF-45).
- En el formulario «Nueva» se deja la categoría vacía: la serie queda en «personal» y sus copias
  salen en la tarjeta de «personal» (RF-58).

## Fuera de alcance
- Sincronizar las recurrentes con Google Calendar.
- Cambiar cómo funcionan los hábitos o los pagos (salvo el icono 🌱 de los hábitos, RF-51).
- Cambiar el resumen de la mañana más allá de poder apagarlo (RF-60 a RF-62).
- Gestionar las series (verlas en lista, editar la plantilla, pausar, reanudar o borrar) por
  Telegram o por voz: se hace en la sección Recurrentes de la página. Por Telegram y por voz solo se
  crean series y se cancela o edita la copia activa.
- Cambiar los pasos de las próximas copias desde la copia: se cambian en la plantilla (RF-37).
- Cambiar el botón de borrar y su confirmación en las tareas que no son copias (RF-33).
- Recuperar una serie eliminada.
- El modo «desde que se completa» en los intervalos de días de la semana y de día del mes.
- Un mensaje propio al aparecer una copia a medianoche (RF-30).
- Convertir una tarea normal que ya existe en recurrente.
- Una vista de historial propia por serie: el historial son las copias en Terminadas.
- Intervalos más complejos: «el último viernes del mes», «cada lunes salvo festivos», en horas o
  en minutos (eso es Insistir), o anuales con fecha propia (se cubren con «cada 12 meses» o «cada
  año», RF-63).
- La seguridad de la página y del acceso remoto (Host, origen, token, sesiones y aprobación por
  Telegram).
- Cambiar cómo funciona Insistir más allá de su nombre, sus textos y su icono.

## Criterios de finalización
- Ningún texto de la función Insistir dice «repetir»; usa el icono 🔔 y no 🔁; ⏰ sigue en el aviso
  normal; «/insistir» y el alias «/repetir» funcionan; las frases de hoy se siguen entendiendo; «No
  insistir entre» conserva su valor; las tareas que ya insistían siguen haciéndolo (RF-1 a RF-7).
- Se crean series por Telegram, por voz y desde la página (caja de arriba, tarjeta de categoría y
  formulario «Nueva») con los cuatro tipos de intervalo (también días de la semana cada N semanas),
  las equivalencias de RF-63, los modos que admite cada uno y su modo por defecto, pasos y opciones
  (también Insistir en una frase con periodicidad de días); «dos veces por semana» pregunta los
  días; la primera copia aparece cuando toca; las frases solo en minutos u horas son Insistir;
  hábito solo con «hábito» y pagos como hoy; lo que no se entiende o se sale de los límites no crea
  nada; el formulario exige título e intervalo y usa sus valores por defecto (RF-8 a RF-17, RF-58,
  RF-59, RF-63, RF-64).
- Las copias aparecen en su fecha (también con «No me molestes») con sus pasos pendientes, las que
  no tienen hora llevan solo el día y vencen al final de su día límite, nunca hay dos activas por
  serie, la siguiente se calcula bien en los dos modos (también con Hermes apagado, con fecha de
  cuando tocaba, y en los días 29 a 31), las anteriores quedan en Terminadas, deshacer (también
  reabriendo un paso) se comporta según sea o no la copia más reciente y posponer no la hace
  aparecer en «Atrasadas» antes de tiempo (RF-18 a RF-29, RF-40, RF-68).
- No hay mensaje a medianoche; las copias sin hora no tienen aviso ⏰; el resumen nombra las copias
  del día y las de fecha pasada van en «Atrasadas»; el aviso a su hora lleva 🔁; Insistir de una
  copia sin hora empieza a la hora del resumen, o desde que aparece si aparece más tarde; con el resumen apagado sale un mensaje propio a la
  hora del resumen de RF-62 (RF-30 a RF-32, RF-55 a RF-57, RF-62).
- El resumen de la mañana se puede apagar y volver a encender como «Cierre del día», sin reiniciar,
  y apagado no se envía; con él apagado, «Planear mi día», «Correos que esperan respuesta» y los
  avisos de Pagos siguen saliendo a la hora de RF-62 (RF-60, RF-61, RF-69).
- Al cambiar el intervalo o el modo con la fecha recalculada ya pasada, la copia aparece al guardar
  con fecha de hoy (RF-70); una copia con hora de aviso que aparece por una acción del usuario
  después de esa hora no manda el ⏰ (RF-71); con la categoría vacía en el formulario, la serie
  queda en «personal» (RF-58).
- Cancelar pregunta «Solo esta vez / Para siempre» en Telegram, con «Solo esta vez / Para siempre /
  No» en el botón de borrar de la página (que cancela y no borra) y en voz o en texto en la voz de
  casa y en la caja, la tarjeta y el micrófono de la página, con plazo de 2 minutos; editar la
  copia pregunta «Solo esta vez / También las próximas» en Telegram, en el editor, en la caja de
  la página y por voz en casa; una frase que no es respuesta no cancela ni pasa a la plantilla y se
  atiende como orden normal; los pasos de una copia cambian solo la copia sin preguntar; «Para siempre» cancela la
  copia (va a Terminadas) y elimina la serie; «cancela todas mis pendientes» cancela las copias
  solo esta vez; los botones pulsados tarde responden «Esa tarea ya cambió» (RF-33 a RF-41, RF-65 a
  RF-67).
- La sección Recurrentes lista las series con su estado y permite crear, editar la plantilla (con el
  recálculo de RF-43), pausar, reanudar y borrar (eliminando la serie y dejando la copia activa
  desvinculada); las copias activas llevan 🔁 con su intervalo en todas las vistas y mensajes de
  pendientes, y en Terminadas solo 🔁, que pierden las de una serie eliminada (RF-42 a RF-48,
  RF-58, RF-59).
- El interruptor «Tareas recurrentes» funciona según RF-49 y RF-50; los hábitos usan 🌱 (RF-51).
- Verificado a 375×812 y 1280×800, en claro y en oscuro, con teclado; plan de diseño de la sección
  Recurrentes y su formulario aprobado y checkpoint visual aprobado (RF-52 a RF-54, RNF-6).
- Los datos de antes siguen funcionando (también la hora del resumen), los tests de RNF-4 y las
  frases de RNF-5 existen, la seguridad no cambió y las pruebas automáticas pasan (RNF-2 a RNF-5,
  RNF-9).

## Dudas abiertas
Ninguna para el usuario.

### Del plan (no se deciden aquí)
- Cómo guardar series, plantillas y el vínculo de cada copia, y la migración compatible con la base
  actual (RNF-3). El usuario propone no renombrar el dato guardado de Insistir.
- Cómo recordar la última hora del resumen de la mañana al apagarlo (RF-62).
- Dónde va la sección Recurrentes dentro de la vista Tareas, su formulario y su diseño según la
  skill `sdd-design` y el lenguaje visual del proyecto, con el plan de diseño presentado antes de
  construir (RNF-6).
- Textos exactos de los mensajes, de las marcas y de las preguntas con botones.
