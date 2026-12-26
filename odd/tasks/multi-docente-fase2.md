# multi-docente-fase2

Plan de tareas de Fase 2 derivado de docs/ANALISIS_MULTIDOCENTE_FASE2.md
(7 rondas de decisiones) y docs/PLAN_FASE2_ETAPAS.md (plan por etapas
aprobado por el usuario 2026-12-24). Ejecución por etapas con pausa de
reporte al final de cada una.

## Specs

- S1 (E3): Identidad de docente: PK operativa = slug del archivo; `cuil`
  opcional (dato del docente; excluido de logs e informes que no lo
  necesiten); `prioridad` opcional (1 = más importante, ascendente).
- S2 (E3): `distritos`: lista de objetos {codigo, activo}, máx 3, cadencia
  anual; formato string legacy sigue válido (= activo); distrito
  inactivo = invisible; unión de ingesta cuenta solo activos de activos.
- S3 (E3): `materias` + `materias_modo: incluir|excluir` (vacío = todas
  en excluir). Modo incluir sin ninguna materia autorizada = estado
  inválido: sin informe + notificación de corrección (incluye códigos
  que no matcheen incumbencias conocidas).
- S4 (E1): Ingesta: faceta de conteo por distrito antes de paginar;
  techo de paginación detectado con certeza (rechazo vs truncamiento
  silencioso) antes del fallback "techo − 20 % aleatorio"; bloques
  apendizando al recipiente; rate limiter entre bloques; tamaños
  aleatorizados; log de conteos/duración/páginas por corrida.
- S5 (E1): Deduplicación por ige: conservar primera lectura + warning de
  severidad máxima ante duplicado con datos distintos (inconsistencia
  severa a investigar; no corta la corrida).
- S6 (E1): Timeout de corrida: `max_duracion_corrida` configurable; al
  vencer cortar y notificar por Telegram (anti-loop).
- S7 (E2): `persistencia_distritos` en config (default ["MERLO"]);
  distritos fuera = lectura efímera; informe por docente se arma de
  tabla ∪ recipiente (ningún docente con informe vacío).
- S8 (E2): Volcado recipiente → tabla ofertas transaccional en el sentido
  más seguro: la tabla nunca se degrada ni borra por fallo de corrida;
  fallo = reintento de ingesta sin destruir lo ya persistido válido.
- S9 (E2): Frescura de estados vía `check/offer` por lote (`idop` =
  base64 con `=→-`, `/→_`, `+→.` de iddetalle separados por `|`);
  re-lectura completa SOLO como reingreso tras fallo.
- S10 (E4): Pipeline de filtros ordenado: materias (pre-combinación, sobre
  el piso global ASIGNATURAS_AUTORIZADAS) → requisito 12 hs (requisito
  formal de la oferta; incumplida = causa propia, error de carga
  recurrible) → horarios ocupados → empalme gap < 30 min. Una causa por
  oferta (la primera que aplica). Oferta sin horario corregible →
  elegible con descripción en el campo horario.
- S11 (E4): Contadores del copete post-filtro por docente; mensaje
  diferenciado «sin ofertas de tus materias». Traslados haversine
  desactivados por config (módulo/coords/tests conservados).
- S12 (E5): Un informe por docente (agrega distritos activos), orden por
  `prioridad` ascendente; envío a SU chat_id con caption; fallo suave;
  exit 0 solo si a todos les fue bien; latidos: sin ofertas de sus
  materias / API caída tras reintentos / notificación de corrección.
- S13 (E6): Extractor de la oblea de Puntaje Ingreso a la Docencia
  (ServaDDo): params base64 documento(DNI)/anio/listado=oficial; cookie
  `z31tst3mp3l`; unidad = FILA (cargoarea, rama); puntaje base = "Por
  Título"; total = td sin rpi siguiente al rpi="bonificante"; NO agregar
  filas de la misma incumbencia; no asumir mapeo letra→nombre de rama
  (NTI A/E/T = 38.29/39.85/42.35; APE 25/49.35). Terminología: CUIL =
  id del docente; PID = código de la asignatura. DNI/CUIL fuera de logs;
  fixtures anonimizados.
- S14 (E7): Enriquecimiento con postulantes: cantidad y orden por oferta;
  ganador por check/offer; bono residencia (+5, campo `pun_res`) en la
  comparación de escalafón; mis.postulaciones por CUIL cruzadas por
  iddetalle; «datos al <fecha>» en el informe; sin CUIL → secciones
  omitidas con nota.
- S15 (transversal): Retrocompatibilidad: sin `--docentes`, comportamiento
  idéntico; verificación diferencial contra origin/main por etapa.

## Tasks (por etapa; ver PLAN_FASE2_ETAPAS.md para el detalle)

- E0 — Reconciliación y andamiaje: T0.1 este ODD reconciliado; T0.2
  `docentes/ejemplo.yaml.example` v2; T0.3 defaults de config
  (`persistencia_distritos`, `max_duracion_corrida`). commit:
- E1 — Ingesta robusta: T1.1 faceta de conteo; T1.2 techo con certeza +
  fallback; T1.3 ingesta a recipiente; T1.4 dedup ige; T1.5 timeout de
  corrida + notificación; T1.6 tests. commits: (ver commit E1)
- E2 — Persistencia y frescura: T2.1 persistencia_distritos; T2.2 volcado
  transaccional; T2.3 check/offer por lote (+ tamaño máx de lote); T2.4
  informes tabla ∪ recipiente; T2.5 validación flujo anulación (reporte);
  T2.6 tests. commits: (ver commit E2)
- E3 — Loader v2: T3.1 esquema v2; T3.2 identidad slug+cuil; T3.3
  validación temprana (materias incluir vacío, códigos desconocidos);
  T3.4 tests. commits: (ver commit E3)
- E4 — Embudo v2: T4.1 pipeline ordenado; T4.2 filtro materias
  pre-combinación + catálogo cargo por faceta; T4.3 regla 12 hs; T4.4
  oferta sin horario; T4.5 copete post-filtro + mensajes; T4.6 traslados
  off por config; T4.7 tests. commits: (ver commit E4)
- E5 — Informe y envío: T5.1 informe por docente + prioridad; T5.2 envío
  fallo suave; T5.3 latidos; T5.4 timeout en informe+envío; T5.5 tests +
  diferencial. commits: (ver commit E5)
- E6 — Extractor oblea: T6.1 extractor implementado (apd_scrap/oblea.py:
  construir_url/parsear_oblea/fetch_oblea/filas_a_dict; 13 tests, suite
  517 passed). commit: 4d24a84. T6.2 obtención real VERIFICADA
  (2026-12-26, fuera de la franja 01:00-05:00 el endpoint responde):
  docente 1 = 239 filas (ramas A/E/G/K/L/T), docente 2 = 113 filas
  (A/E/K/L/T), ciclo 2027; guardadas en docentes/obleas/*.json
  (datos personales, excluidos de git vía .gitignore). Validación: los
  pares autoritativos del análisis matchean exactamente (NTI T/E/A
  38.29/39.85/42.35, APE A 49.35, MTM base 15, EFF base 10). commits:
- E7 — Enriquecimiento: T7.1 postulantes ✓; T7.2 ganador via
  check/offer ✓ (bono pun_res pendiente de escala, dato ya en BD);
  T7.3 mis.postulaciones PENDIENTE (requiere sesion del docente, 302 ->
  login verificado); T7.4 fecha de datos en copete ✓; T7.5 sin CUIL no
  bloquea (solo piezas propias, con sesion); T7.6 tests ✓. commits:
  (ver commit E7)
- E8 — Endurecimiento: T8.1 respaldo stateless verificado (diferencial
  sin diferencias); T8.2 log consolidado por corrida ✓; T8.3
  investigaciones abiertas registradas ✓; T8.4 docs finales ✓. commits:
  (ver commit E8)

## Log

- L1: Análisis en docs/ANALISIS_MULTIDOCENTE_FASE2.md cerrado tras 3 rondas de zonas grises (usuario 2026-12-23). Plan presentado para aprobación.
- L2 (usuario, 2026-12-23, 5ª ronda): arquitectura definida — home server stateful principal (recipiente alimenta la tabla ofertas; re-lectura completa por corrida porque el ige cambia de estado), Actions stateless de respaldo; cuil opcional con limitaciones aceptadas; flujo real: cierre 7:30-10:00, reportes fin de día, ofertas válidas con ≥12 hs de publicación.
- L3 (usuario, 2026-12-24): análisis del plan (15 hallazgos) resuelto en la 7ª ronda del doc de Fase 2; inventario de 11 endpoints verificados (Solr ofertas, check/offer por lote, oblea PID de puntajes por incumbencia+rama, mis.postulaciones por CUIL, bono residencia pun_res=5 en postulantes); hipótesis de carga masiva descartada; hipótesis de anulación/recarga confirmada. Solo documentación: ninguna tarea iniciada. Al arrancar Fase 2, revisar "Próximos pasos documentados (NO ejecutados)" en el doc y reconciliar este ODD (la re-lectura completa de L2 puede afinarse con check/offer).
- L4 (usuario, 2026-12-24): plan por etapas aprobado — «comience el plan, en cada etapa haga una pausa indicando lo realizado en la etapa y lo que va a realizar en la siguiente». Datos reales de docentes cargados en docentes/1.yaml y docentes/2.yaml (id 1 = usuario; id 2 con CUIL 20924061902, residencia Merlo y horarios ocupados IAE/PRM/SHN/CME). E0 iniciada.
- L5 (2026-12-24): Etapa 0 completada (commit 11d1450). Etapa 1 completada: faceta por distrito (125 distritos verificados contra API real), ingesta en bloques con techo de paginación con certeza (Merlo: 57 docs, 1 bloque, server acepta 5000), dedup ige primera lectura + warning severo, guardia de corrida con timeout configurable y notificación Telegram (run_lectura y _correr_docentes, sin reintento tras timeout). 17 tests nuevos; suite 455 passed; corrida real --lectura -d merlo exit 0.
- L6 (2026-12-24): Etapa 2 completada: apd_scrap/stateful.py (distritos_persistibles, volcar_a_tabla por-distrito con fallo suave y sin borrado, iges_con_cambio_estado movido desde pipeline, completar_desde_bd para informes tabla ∪ recipiente), scraper.fetch_check_offer con _enc_idop (formato validado contra la app) y SESIÓN DEDICADA con LegacyHttpAdapter — hallazgo: check/offer exige SECLEVEL=1 y falla con el adaptador de las ofertas (select funciona con ambos); smoke real: 3 ids reales devueltos (estado Anulada, confirma flujo anulación/recarga). 11 tests nuevos; suite 466 passed.
- L7 (2026-12-24): Etapa 3 completada: loader v2 en apd_scrap/docentes.py — distritos objetos {codigo,activo} (+ strings legacy), materias_modo incluir|excluir con regla de docente sin materias (solo con modo EXPLICITO; el legacy sin clave = todas, retrocompat), prioridad ascendente con sin-prioridad al final, cuil opcional, chat_id 0 = pendiente, horarios_ocupados extendidos v2 con validacion desde/hasta; _validar refactorizado a helpers (cc 47 -> bajo). YAML reales 1.yaml/2.yaml cargan; 14 tests nuevos (480 total); corrida real exit 0.
- L8 (2026-12-24): Etapa 4 completada: embudo v2 (materias_efectivas pre-combinacion sobre el piso global; regla 12 hs con CAUSA_PUBLICACION_12HS fail-open y parseo de ISO-Z real; oferta sin horario -> ELEGIBLE con marca _horario_ilegible, no compite en solapes; motivo con precedencia 12hs>solape>traslado>ilegible); pipeline multi-docente aplica whitelist por docente + traslados ON/OFF por config (default OFF) + mensaje diferenciado sin_ofertas_materias; whitelists reales cargadas (izaguirre 247, docente 2 123); hallazgo real: areaincumbencia es el codigo, fechas ISO con Z. 21 tests nuevos (493 total); ruff+mypy limpios; corrida real multi-docente exit 0.
- L9 (2026-12-24): Etapa 5 completada: verificacion con envio real x2 (SIM 2026-12-16 y 2026-12-11, embudo con whitelists+ocupacion reales, ambos docentes con elegibles); ajustes visuales del usuario aplicados (Incompatibilidad Horaria, escuela completa, +15mm ultimo campo); _ocupacion_docente soporta formato v2; PDF marca 'SIN HORARIO (error de carga - recurrible)' para _horario_ilegible (S10); docente duplicado unificado (izaguirre.yaml fusionado en 1.yaml y eliminado, 2 docentes activos); diferencial --lectura vs origin/main SIN DIFERENCIAS; 494 passed.
- L10 (2026-12-24): Etapa 7 completada: apd_scrap/enriquecimiento.py (postulantes por ige + ganador via check/offer un llamado, fallo suave); PDF columna Postul. en elegibles (ANCHOS_ELEGIDOS 8 columnas, 253mm) + copete 'datos al <fecha>'; mis.postulaciones documentado como pendiente de sesion (inventario 12). Smoke real: ige 4455369/4455370 con 6 postulantes y ganadores reales. 5 tests nuevos (499 total).
- L11 (2026-12-24): Etapa 8 completada: log consolidado por corrida multi-docente (T8.2), diferencial --lectura vs origin/main sin diferencias (T8.1), docs finales (IMPLEMENTACION_FASE2.md, estado del plan). FASE 2 IMPLEMENTADA salvo pendientes: E6 oblea (horario endpoint), mis.postulaciones (sesion). 499 passed; ruff+mypy limpios.
- L13 (usuario, verbatim): «muesvalo a lo ultimo en el backlog, cada docente conoce sus tiempos ocupados, como no es un endpoint publico, prefiero que esos datos los aporte el docente, con o sin codigo de escuela.» — Decision sobre T7.3 (mis.postulaciones): queda al FINAL del backlog; no se automatiza sesion; los datos propios del docente se cubren con carga manual en el YAML (horarios_ocupados v2 ya soporta bloques {dia, horario, escuela} con escuela opcional). T7.3 pasa a pendiente de decision futura, no trabajo ejecutable.
- L15 (usuario, verbatim): «aclaración debe tomar mi puntaje 2026. No lo
  perista, pero si lo hace que sea solo como un histórico, el año ya
  termina y no se va a utilizar» — comparación de escalafón con oblea
  del ciclo EN CURSO de las postulaciones (oblea_anio en config.yaml,
  default 2026); el artefacto docentes/obleas/*-2026.json queda solo
  histórico (gitignored, sin refresh). Verificaciones del usuario
  contra datos reales: postulación ganada EIN/EAU/CYA A 2026 = 41.79
  (match exacto oblea 2026); ige 4445751 IAF/E = oblea 25.84 + bono 5
  (pun_res real) = 30.84 designado. Reglas confirmadas: oblea SIN bono;
  ciclo de la oblea debe coincidir con el ciclo de la oferta.
- L14 (2026-12-26): T7.2 completada: apd_scrap/escalafon.py (indice
  (cargoarea, nivel) desde el artefacto JSON de oblea;
  descnivelmodalidad de la oferta mapea al prefijo de la denominacion,
  match exacto normalizado, sin match = sin dato; bono +5 solo con
  distrito_residencia declarado y coincidente; posicion = 1 + mayores
  estrictos); enriquecer_elegidos/texto_postulantes ampliado ('Vos:
  X (+5 residencia) (pos. est. N/M)'); pipeline carga
  docentes/obleas/{slug}-2027.json con fallo suave; loader nuevo campo
  distrito_residencia. 22 tests nuevos, suite 539 passed, mypy/ruff
  limpios. commit: e69b6d2. Ajuste PDF del usuario: prefijo 'Reemplaza
  a: ' eliminado del campo (cabecera redundante), ancho intacto —
  commit: b7135f8. BLOQUE 1 COMPLETO (E6 + T7.2). Slice: 870 lineas
  en 4 commits desde origin/main — corte de slice en b7135f8.
- L12 (2026-12-24): Regla de envio del usuario: en corridas REALES solo se envia a docentes con chat de Telegram; docentes sin alta (chat_id None/0) se omiten del envio con warning y NO son fallo de corrida (exit 0). Simulaciones apuntan al chat de izaguirre explicitamente. Fix previo: latido sin-materias muestra las Publicadas reales (57, no 0). Verificacion real: envio de 2 latidos diferenciados (exit 0). 501 passed; ruff limpio. FASE 2 CERRADA salvo E6 (oblea, horario) y mis.postulaciones (sesion).
