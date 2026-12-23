# Análisis: multi-docente Fase 2 (escalado, datos y configuración)

Análisis solicitado por el usuario 2026-12-23. NO implementa nada: fija
posiciones de diseño y marca las decisiones pendientes de confirmación
(**DECISIÓN**). Es complemento de docs/ANALISIS_MULTIDOCENTE.md (Fase 1).

## 1. Clave primaria de docente: CUIL vs ID

Candidatas:

| Opción | Pros | Contras |
|---|---|---|
| **A. CUIL como PK** | Dato único por persona, natural, ya maneja el dominio escolar | Es dato personal sensible: ahora mismo `docentes/*.yaml` es versionable; meter CUIL ahí (o peor, en logs/informes) amplifica exposición |
| **B. ID interno corto (recomendado)** | Estable, no revela datos personales, sirve para ordenar, es la clave de todo (YAML ↔ informe ↔ log) | Un dato más que mantener (pero el nombre del archivo YA es un ID de facto) |
| **C. Ambas (ID como PK, CUIL como atributo opcional)** | Lo mejor de las dos: el CUIL solo se usa cuando hace falta (escalafón real, p. ej.) y vive opcional en el YAML | — |

**Recomendación: C.** ID corto derivado del nombre del archivo
(`izaguirre.yaml` → `id: izaguirre`, validado slug), con `cuil` como
campo opcional. El `id` resuelve la prioridad de armado de informes PDF:
orden de reporte = campo nuevo `prioridad` (int, opcional, default =
orden alfabético del id). El CUIL solo se agrega cuando se implemente el
puesto real en el escalafón, y queda excluido de logs.

**Privacidad:** la información es pública entre docentes, no al público
general. Implicancia operativa: el repo NO debe publicarse con datos de
docentes reales si se hace público (decisión "No publicar por ahora"
cubierta); el PDF/Telegram ya está acotado a los chats de los docentes.
**DECISIÓN** — confirmar C y el campo `prioridad`.

## 2. Geolocalización: posición general para escuelas sin coords

Estado: 82 escuelas con coords (seed ActosPublicos, DM/MS); el resto de
los partidos sin geolocalizar. Geolocalizar es manual y progresivo.

**Posición general (recomendada, ya implementada así):**

1. **Merlo (distrito de BD y detalle): geolocalización obligatoria en el
   mediano plazo** — el informe de Merlo con traslados estimados es el
   producto central. El JSON de coords se completa gradualmente; mientras
   falte una escuela de Merlo, esa pareja de escuelas usa el proxy.
2. **Escuelas sin coords (cualquier distrito): proxy de hueco de reloj**
   — hueco < 30 min entre escuelas distintas → caída
   `CAUSA_TRASLADO_MENOR_30` (comportamiento conservador actual). Es la
   posición ya implementada en T3: **coherente, no requiere acción**.
3. **Causa visible**: cuando el informe caiga por proxy, el motivo
   "Traslado < 30 min" ya distingue del estimado "Traslado insuficiente";
   el usuario puede saber qué pares aún dependen de coords.

**Mantenimiento:** el JSON `escuelas_coords.json` se completa a mano
(campo `fuente` ya existe para auditar el origen de cada coord).
**DECISIÓN** — confirmar esta posición como política oficial.

## 3. Lectura de la API: estrategia de ingesta multi-distrito

Flujo correcto (y ya implementado): **unión de distritos de los docentes
activos → una lectura por distrito → embudo por docente sin re-lecturas**.

El riesgo real con 9 distritos (3 docentes × 3) es la **ráfaga inicial**:
9 lecturas consecutivas contra la misma API. Evaluación de alternativas:

| Estrategia | Riesgo de baneo | Latencia del informe | Complejidad |
|---|---|---|---|
| A. Leer TODO al inicio (actual) | Máximo: 9 pedidos seguidos | Mínima | Ya implementada |
| B. Leer bajo demanda por docente | Re-léen distritos compartidos (violación de S3) | Media | Alta (invalida la unión) |
| **C. Unión ordenada con pausa intercalada (recomendada)** | Bajo: 1 pedido por distrito, separados por el rate limiter existente + espera configurable | Baja-media (pocos segundos extra) | Mínima: solo ajustar el rate limiter al loop de unión |

**Decisión del usuario (2026-12-23): C con unión a demanda en
recipiente temporario.** La unión NO se lee de una sola ráfaga: cada
distrito se lee en **bloques paginados que se van agregando a un
contenedor temporario** (archivo o memoria), de modo que las lecturas se
espacian naturalmente mientras se construye la unión, y los informes se
armar cuando la unión completa terminó (sin volver a leer).

### Paginación con tamaño aleatorio

Dato del usuario: la API entrega ~2000 registros por pedido. Para no
dejar una firma de paginación constante:

- Tamaño de página por pedido: **aleatorio 5000 ± 10 %** (4500-5500),
  generado por pedido. Nota: si el servidor impone su propio límite por
  respuesta (2000), el parámetro queda como techo y la variación igual
  diversifica el patrón; a validar contra la API real en la implementación.
- Entre bloques: espera del rate limiter existente (la misma pieza de
  `fetch_postulantes`), sin dormir fijo.
- Los reintentos de corrida completa ya cubren el caso "API caída".

### Recipiente temporario: tamaño (decisión 2026-12-23)

El tamaño se comprueba **empíricamente con revisión periódica**: la
cantidad puede tardar en crecer y luego crecer rápido según los
distritos que aporten los docentes nuevos (puede haber solo 2 docentes,
o 20, y los docentes con distritos ya ingestados no hacen crecer el
recipiente). Regla operativa: la corrida **loguea el tamaño del
recipiente** (docentes y docs por distrito) en cada corrida para seguir
la evolución; el salto memoria→archivo se decide con esos datos, no por
anticipación.

### Temporal de ofertas publicadas (resuelto)

**Recipiente temporario de la corrida, a demanda**: la unión se arma
apendizando los bloques leídos (en memoria; archivo temporario solo si el
volumen lo amerita, con borrado garantizado al final de la corrida). El
informe por docente se arma una única vez al final, leyendo del
recipiente — nunca re-consultando la API. El recipiente muere con la
corrida (stateless preservado); no es historial ni segundo lugar de
verdad frente a la BD.

## 4. Persistencia BD: alcance por distrito

Situación: detalle e historial solo Merlo; 125 distritos en la provincia,
no se llegarán a todos.

**Posición recomendada:** la persistencia completa queda **seleccionable
por distrito** (lista explícita en config; hoy `["MERLO"]`). Los
distritos de los docentes NO incluidos en esa lista se tratan como
lectura efímera (solo informes, sin BD). Esto mantiene la BD chica,
backups rápidos y el esquema de estados/postulantes enfocado donde hay
historial real.

**DECISIÓN** — confirmar `persistencia_distritos: ["MERLO"]` en config.

## 5. Distritos y materias configurables (qué tomar y qué no)

Datos del usuario:
- Los distritos los elige cada docente **una vez al año**, **máximo 3**.
- Puede elegir menos de los posibles: tiene Merlo, Ituzaingó y Moreno,
  pero elige buscar **solo en Merlo**.

**Diseño recomendado:** el distrito declarado (interés) y el distrito
consultado (ingesta activa) se separan:

```yaml
# docentes/izaguirre.yaml — distritos: lista de objetos
distritos:
  - codigo: MERLO
    activo: true        # se ingesta y se informa
  - codigo: ITUZAINGO
    activo: false       # declarado, hoy sin búsqueda
  - codigo: MORENO
    activo: false
```

- Regla de vigencia: el usuario actualiza la lista una vez al año (misma
  cadencia que los puntajes, registro ya existente en Fase 1).
- El validador acepta también el formato actual `distritos: ["MERLO"]`
  (string = activo true) para no romper nada.
- La **unión de ingesta** cuenta solo los distritos activos de docentes
  activos; los inactivos quedan declarados para cuando se activen.
- **Materias** (decisión del usuario 2026-12-23): la selección de
  materias también tiene **cadencia manual anual** (misma que distritos y
  puntajes): el usuario tiene 200+ materias posibles y declara en el YAML
  cuáles le interesan para el informe PDF; el resto no se reporta.
  - `materias` del docente: lista explícita de incumbencias deseadas
    (vacío = todas, como hoy); se actualiza por orden del usuario.
  - El filtro duro del embudo (`ASIGNATURAS_AUTORIZADAS`) actúa como piso
    global; el filtro del docente se aplica sobre lo que pasa ese piso.
  - Tarea de Fase 2: conectar el filtro por materias del docente al
    embudo (filtrar `cand` por incumbencia del docente antes de evaluar).

**DECISIÓN** — confirmar el formato de `distritos` con `activo` por
distrito y la conexión del filtro de `materias` al embudo.

## 6. Código de escuela completo (multi-distrito)

Dato del usuario: al haber escuelas de varios distritos, hay que guardar
el **código completo** de escuela en todo caso donde se identifique una
escuela.

**Estado actual y posición:**

- La BD ya guarda el código completo (`ofertas.escuela` = `0136DM0453`):
  sin cambio.
- El embudo compara por clave de 6 letras (`DM0453`): es correcto porque
  el sufijo ES el código provincial de la escuela y el prefijo es el
  código del distrito-escuela de origen; dos entradas de la misma escuela
  en distritos distintos comparten sufijo. **Validado por el usuario (2026-12-23)**: los
  códigos de escuela no se repiten — el código de distrito está contenido
  en el código de la escuela, por lo que el sufijo identifica
  unívocamente a la escuela y la comparación por clave de 6 letras es
  segura para todos los distritos (sin validación adicional pendiente).
- `escuelas_coords.json` sigue claveado por sufijo (provincial, único por
  escuela): correcto para multi-distrito.
- Los informes ya muestran el sufijo (`escuela[-6:]`): con multi-distrito
  conviene **agregar el distrito a la fila del informe** (la oferta ya
  trae `descdistrito`) para distinguir escuelas homónimas visualmente.
  **DECISIÓN** — agregar columna Distrito al PDF (pequeña, Fase 2).

## Resumen de decisiones (confirmadas por el usuario 2026-12-23)

1. PK de docente: **ID interno** (slug del archivo) + `prioridad` opcional
   para el orden de informes; `cuil` opcional, excluido de logs. **OK**
2. Política de geolocalización: Merlo obligatorio progresivo; resto y
   faltantes → proxy de hueco de 30 min. **OK**
   Prioridad de informes: **prioridad 1 es la más importante; a mayor
   número, menor importancia** (orden ascendente). **OK**
3. Ingesta: **unión a demanda en recipiente temporario**, bloques
   paginados de tamaño **aleatorio 5000 ± 10 %** (5000 aceptado como
   pedido; si la API lo rechaza, **techo real − 20 % aleatorio**),
   esperas del rate limiter entre bloques; informes al final desde el
   recipiente. **OK**
4. BD: persistencia completa por lista explícita `persistencia_distritos`. **OK**
5. Distritos por docente: lista de objetos `codigo` + `activo` (cadencia
   anual, máx. 3); **materias con la misma cadencia manual anual**
   (lista explícita de interés, vacío = todas). La materia no deseada
   **no se incluye en el reporte y se excluye ANTES de la combinación**
   (filtro previo, optimiza tiempos y recursos). **OK**
6. Código de escuela completo en BD (ya cumple); **unicidad del sufijo
   validada por el usuario**; columna Distrito en el informe como tarea
   pequeña de Fase 2. **OK**

## Log

- L1 (usuario, 2026-12-23): «Datalle de punto 3. Me refiero a ir realizando la union a demanda en un archivo o recipiente temporario para espaciar naturalmente las lecturas... realizar de forma aleatoria de a 5000 +/- 10%.» + cadencia manual también para materias (200+ posibles, algunas no interesan) + códigos de escuela sin repetición (el código de distrito está contenido en el código de escuela). «El resto de los puntos creo que no contienen correcciones».
- L2 (usuario, 2026-12-23): respuestas a las zonas grises — (1) 5000 aceptado, si no: techo −20 % aleatorio; (2) prioridad 1 = más importante, ascendente; (3) materia no deseada excluida ANTES de la combinación, sin aparecer en el reporte; (4) tamaño del recipiente se comprueba empíricamente con revisión periódica (puede haber 2 docentes o 20; distritos ya ingestados no lo hacen crecer).

## Zonas grises resueltas (2ª ronda, usuario 2026-12-23)

1. **ige**: es la clave de la oferta y crece indefinidamente; los ige
   repetidos observados fueron errores de la BBDD (anomalía). Regla en
   la unión: ante un ige duplicado en el recipiente, **conservar la
   primera lectura y loguear warning** (anomalía a investigar), sin
   cortar la corrida.
2. **Contadores del copete**: **post-filtro, particular de cada
   docente** — el caption de cada informe refleja lo que ese docente ve
   tras sus exclusiones de materias.
3. **Fallo a mitad de unión**: reintento de corrida completa (lo
   recomendado). El recipiente se descarta y se re-lee.
4. **Distrito inactivo**: completamente invisible (lo recomendado),
   igual que las materias excluidas.
5. **Columna Distrito en el PDF**: **no es necesaria** — el código de
   escuela ya incluye el distrito y cada docente conoce sus pocas
   escuelas. Descartada.

## Zonas grises resueltas (3ª ronda, usuario 2026-12-23)

1. **ige duplicado**: NO se fija política a priori — «veremos que dicen
   las pruebas, es un error importante para suponer como corregirlo».
   La unión loguea warning por duplicado (sin decisión de conservación)
   y la anomalía se investiga con evidencia cuando aparezca.
2. **Sin ofertas con filtro**: mensaje diferenciado **«sin ofertas de
   tus materias»** (opción b) para no confundir servicio caído con
   filtro restrictivo.
3. **Criterio de aceptación/negación de materias configurable**: el caso
   del usuario es minoría de distritos / mayoría de materias, pero «se
   debería elegir criterio de aceptación o negación en todos los casos
   que se presenten situaciones como esta». Diseño: campo
   `materias_modo: incluir | excluir` junto a la lista `materias`
   (incluir = lista es whitelist de interés; excluir = lista es
   blacklist de descarte; vacío = todas, default documentado). Así el
   criterio se elige por caso, no por convención.

## 7. Ajuste del usuario (2026-12-23, 4ª ronda): CUIL como id natural y equipo con estado

### CUIL como id natural del docente

El CUIL vuelve a primer plano: es el **id natural** y es **necesario**
para funciones futuras — la ingesta de incumbencias/puntajes por parte
del sistema necesita el DNI (incluido en el CUIL), y las materias
autorizadas las dará el informe de la plataforma web cuyo endpoint el
usuario todavía no identificó empíricamente.

Ajuste a S1/T1: el docente lleva `cuil` (dato real del docente, dato
personal — sigue excluido de logs e informes que no lo necesiten) y el
id interno corto queda como referencia operativa del archivo (nombre del
YAML), no como identidad de persona. La identidad de persona es el CUIL;
la identidad de configuración es el slug.

### Equipo definitivo con estado: la BD como recipiente

Posición del usuario: si el equipo definitivo que procesa los envíos
**conserva estado**, el recipiente temporario deja de ser necesario:

1. **La tabla `ofertas` funciona de recipiente** para el armado de los
   PDF: la ingesta guarda las Publicadas en la BD y los informes se
   arman leyendo de la tabla, no de memoria/temporal.
2. **La tabla `postulantes` enriquece el informe**: cuántos postulantes
   hay en cada oferta, el puesto del docente destinatario del informe
   (escalafón real), o si directamente no tiene postulantes — buena
   oportunidad para postularse. (Conecta con el diseño de puntajes por
   materia de la Fase 1.)
3. **Ventana de cierre de ~3 hs**: todas las ofertas cierran en una
   franja pequeña de 3 hs consecutivas, así que la tabla ofertas puede
   servir además de **cache temporal**, cotejando solo si hay ofertas
   nuevas (lectura incremental por ige) dentro de la ventana.

Implicancia arquitectónica: existen dos modos de operación y hay que
definir su convivencia:

- **Modo stateless (actual)**: modo lectura sin BD, pensado para GitHub
  Actions y pruebas. Sigue existiendo.
- **Modo stateful (equipo definitivo)**: ingesta con BD + informes desde
  la tabla + enriquecimiento con postulantes. Requiere BD en el equipo
  que procesa envíos y corro en ventanas (la franja de cierre).

El diseño de Fase 2 (recipiente temporario, paginación aleatoria, rate
limiter) aplica al modo stateless y a la INGESTA del modo stateful: en
el stateful el recipiente es la tabla, pero la paginación aleatoria y el
espaciado de lecturas siguen siendo la política de acceso a la API.

## 9. Datos adicionales (6ª ronda, usuario 2026-12-23)

1. **Unidad mínima de consulta**: para el reporte PDF se consulta las
   Publicadas de **un partido por vez** (no por restricción de la API
   sino por volumen). Confirma el diseño: la unión se construye
   distrito por distrito.
2. **Simplificación del embudo**: para el armado del reporte PDF
   **bastaría con controlar** (a) superposición horaria entre
   `horarios_ocupados` del docente y las ofertas, y (b) situación de
   empalme entre escuelas distintas — «cada docente conoce su recorrido
   diario, y eso simplifica muchísimo el embudo». Pone en revisión la
   capa de traslados haversine ya implementada (ver zonas grises).
3. **Hipótesis de carga masiva de la aplicación web**: el frontend
   parecería cargar **todas las ofertas de una sola vez** al ingresar
   (sensación: fuera del horario activo (~1 am), sin recargar la página
   se sigue filtrando sin problema; al recargar ya no hay acceso). Si es
   cierto, permitiría cargar los datos de los 125 distritos de una vez
   simulando ser la aplicación, con riesgo bajo de detección/baneo.
   **Posición acordada: por ahora continuar con lo conocido (un partido
   por vez, con cuidado)**; la hipótesis se registra como línea de
   investigación empírica (observar el tráfico con DevTools al ingresar
   a la app) sin usarla hasta validarla.

## Resolución 6ª ronda (usuario 2026-12-23)

1. **(a)**: embudo simplificado a solo solapes; capa de traslados
   **desactivada por config** (módulo, JSON de coords y tests se
   conservan para reactivación futura).
2. **Empalme**: se conserva el único chequeo gap < 30 min entre escuelas
   distintas, sin configuración adicional.
3. **Investigación de carga masiva**: queda en Fase 2, y el usuario pide
   ayuda para **encontrar primero el endpoint** que devuelve el universo
   completo de ofertas en una sola llamada — gran ganancia y
   simplificación (observación con DevTools del tráfico al ingresar a la
   app web; sin automatizar nada hasta validar).

## Zonas grises de la 6ª ronda

1. **Destino de la capa de traslados haversine** (ya implementada y con
   tests): ¿(a) se simplifica el embudo a solo solapes y se DEGRADA la
   capa de traslados a desactivada por config (queda disponible para
   cuando se necesite), (b) se elimina del embudo y queda como módulo
   standalone, o (c) se conserva activa como hoy? Recomendación: (a) —
   off por default en el embudo, el JSON de coords y el módulo quedan
   para el futuro, cero pérdida del trabajo hecho.
2. **Empalme entre escuelas distintas**: la regla vigente es gap < 30 min
   → caída (proxy). En la simplificación, ¿se conserva el gap de 30 min
   como único chequeo entre escuelas distintas? Recomendación: sí, sin
   gap configurable por ahora (cada docente conoce su recorrido).
3. **Investigación de carga masiva**: ¿se agrega como tarea de
   exploración (DevTools sobre la app, sin automatizar nada aún) o se
   deja fuera del alcance de Fase 2? Recomendación: tarea de
   investigación manual del usuario (él ya maneja DevTools), sin cambios
   de código hasta validar.

## Cierre del análisis

Plan detenido a la espera de resolver las 3 zonas grises de la 6ª ronda.
- L3 (usuario, 2026-12-23): 3ª ronda — (1) ige duplicado: sin política a priori, se investiga con pruebas/evidencia; (2) opción (b) mensaje diferenciado; (3) criterio de aceptación/negación elegible por caso → `materias_modo: incluir|excluir`.
- L4 (usuario, 2026-12-23, 4ª ronda): «El cuil es el id natural para identificar docentes... se necesita dni (incluido en el cuil). Las materias autorizadas te lo da el informe que me queda pendiente identificar empiricamente el endpoint.» + «si el equipo definitivo que va a procesar los envíos es mejor que conserve estado... la propia tabla de ofertas funciona de recipiente... tabla postulantes... cuantos hay en la oferta, si el puesto del docente... o si directamente todavía no tiene postulantes» + «todas las ofertas cierran en una pequeña franja de 3hs consecutivas, la tabla ofertas hasta puede servir de cache temporal además de recipiente, solo debiendo cotejar si hay ofertas nuevas».

## 8. Resolución 5ª ronda (usuario 2026-12-23): arquitectura definida

1. **Equipo principal: home server stateful; GitHub Actions de respaldo**
   (stateless, con sus limitaciones). El recipiente, una vez alimentado
   por completo y hechos los informes, **alimenta la tabla ofertas**
   (registros nuevos y cambios) — parte de la ingesta de la tabla queda
   pre-procesada por el recipiente.
2. **Frescura de estados**: el ige es el id de la oferta y es la oferta
   (su ige) la que cambia de estado. Por lo tanto la lectura incremental
   por ige_minimo NO alcanza para detectar cambios de estado: en el modo
   stateful cada corrida **re-lee el set completo de Publicadas** de los
   distritos activos (mismo patrón que `detectar_cambios`, que ya existe)
   y la BD registra nuevos y cambios de estado. El volumen por distrito y
   día lo permite.
3. **Frescura de postulantes**: aceptada, indicando "datos al <fecha>"
   en el informe.
4. **CUIL**: opcional, aceptando las limitaciones — sin cuil no hay
   automatización (materias se cargan manualmente para ese id de docente).
5. **Flujo real del día** (dato del usuario): las ofertas **cierran entre
   7:30 y 10:00**; las escuelas cargan ofertas de día y **al final del
   día ya no se cargan más** (escuelas cerradas); los reportes se envían
   al final del día; una oferta debe estar **publicada al menos 12 hs**
   para ser considerada válida (hora de carga vs hora de cierre).

### Flujo stateful recomendado (día tipo)

- **Corrida de mañana (post-cierre ~10:00-10:30)**: re-lectura completa
  de Publicadas de los distritos activos → BD (nuevos + cambios de
  estado, patrón detectar_cambios). El recipiente en memoria alimenta la
  tabla al terminar la unión.
- **Corrida de cierre de día (tarde/noche)**: re-lectura completa de
  nuevo (por si algo cambió de estado o se cargó tarde) + armado de
  informes desde la tabla ofertas + enriquecimiento con postulantes
  (cantidad, puesto del docente, sin postulantes → oportunidad) +
  envío por Telegram. Sin recipiente: la tabla es el recipiente.
- La regla de **12 hs de publicación** se evalúa como filtro de calidad
  (una oferta cargada a última hora y cerrada al día siguiente 7:30 ya
  cumple; una oferta de cierre mismo día con < 12 hs se marca/cae con
  causa propia — a definir en implementación con datos reales).

### Costo de tener dos caminos armados

- El núcleo compartido (docentes loader, embudo, traslados, filtro de
  materias, generadores de informe) es único: los dos caminos difieren
  SOLO en la fuente de datos (recipiente en memoria vs tabla ofertas) y
  en el enriquecimiento con postulantes.
- Costo de mantenimiento: bajo mientras el modo stateless siga siendo el
  modo lectura actual (ya armado y con paridad CLI). El stateful se agrega
  como nuevo flujo con sus propios tests; el riesgo de divergencia se
  controla porque evaluar()/generar_pdf() son funciones puras compartidas.
- Conclusión: conviene mantener ambos (Actions stateless como respaldo de
  disponibilidad; home server stateful como producto principal con
  enriquecimiento). NO se descarta ninguno.

## Cierre del análisis

1. **Dónde corre el equipo definitivo**: ¿el equipo con BD (estado) es el
   home server/VPS actual con tareas programadas, o otro? Determina si
   el modo stateful reemplaza al stateless en producción o conviven
   (Actions stateless de respaldo + home server stateful).
2. **Frescura de estados en la tabla como cache**: dentro de la ventana
   de 3 hs, ¿cómo se coteja el estado de ofertas ya guardadas? La
   lectura incremental por ige trae ofertas NUEVAS, pero una oferta ya
   en BD puede pasar de Publicada a Adjudicada sin cambiar de ige.
   ¿Se re-lee el estado de todas las ofertas de la ventana en cada
   corrida (fetch de refresco), o se confía en la franja (una corrida
   por ventana que re-lee todo)? Recomendación: en cada corrida del
   stateful, re-consultar el ESTADO de las ofertas Publicadas vigentes
   de los distritos activos (pedido liviano) y luego lo nuevo por ige.
3. **Frescura de postulantes para el puesto en el informe**: el puesto
   del docente / cantidad de postulantes es tan fresco como la última
   corrida de `actualizar_postulantes`. ¿Se acepta esa frescura (y se
   indica en el informe "datos al <fecha>") o la corrida stateful
   dispara también la actualización de postulantes de las ofertas
   elegibles? Recomendación: aceptar frescura + indicar la fecha, y
   dejar el disparo automático como fase posterior.
4. **CUIL obligatorio desde cuándo**: la ingesta de incumbencias por el
   sistema no existe todavía (endpoint pendiente). ¿El YAML exige cuil
   desde Fase 2 (preparar el terreno) o se mantiene opcional hasta que
   exista el cliente del endpoint? Recomendación: opcional con campo
   reservado; obligatorio recién al conectar la ingesta de incumbencias.
5. **Ventana de cierre y cadencia de corridas**: ¿cuántas corridas por
   ventana (una al inicio, una al cierre, cada X minutos)? Depende de
   la franja real (¿cuáles 3 hs?) y del timer actual del home server.
- L5 (usuario, 2026-12-23, 6ª ronda): consulta mínima = un partido por vez (volumen); simplificación del embudo a solapes (horarios ocupados + empalme entre escuelas) porque cada docente conoce su recorrido; hipótesis de carga masiva de la app web (frontend aparentemente carga todas las ofertas de una vez; fuera de horario sin recargar se sigue filtrando) — por ahora seguir con cuidado, registrar como investigación.
- L6 (usuario, 2026-12-23): resoluciones — traslados (a) desactivado por config, empalme gap 30 min sin config, y ayuda para encontrar el endpoint del universo de ofertas (investigación DevTools, fase 2).
