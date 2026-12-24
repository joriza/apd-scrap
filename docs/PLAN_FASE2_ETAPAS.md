# Plan de implementación Fase 2 multi-docente — por etapas

Fecha: 2026-12-24. Base: `docs/ANALISIS_MULTIDOCENTE_FASE2.md` (decisiones
1ª-7ª ronda + inventario de 12 endpoints) y `docs/SESION_2026-12-24.md`.

## Estado de implementación (2026-12-24)

| Etapa | Estado |
|---|---|
| E0 Reconciliación | ✅ commit 11d1450 |
| E1 Ingesta robusta | ✅ commit 3ea5bff |
| E2 Persistencia stateful | ✅ commit 9021bd2 |
| E3 Loader v2 | ✅ commit 0b2b526 |
| E4 Embudo v2 (+4b ajustes visuales) | ✅ commits ed6b534, f591ffd |
| E5 Informe/envío | ✅ commit 365f7a8 |
| E6 Extractor oblea | ⏸️ SALTEADA (horario del endpoint; implementar en horario hábil) |
| E7 Enriquecimiento | ✅ commit edea6db (mis.postulaciones pendiente de sesión) |
| E8 Endurecimiento | ✅ (ver commit E8) |

Verificación con envíos reales: simulaciones 2026-12-16 y 2026-12-11
(DESIGNADA→Publicada de la BD), PDFs revisados por el usuario.

Regla de etapas: cada una entrega algo verificable de punta a punta, se
cierra con tests y commit propio, y NO depende de etapas posteriores para
funcionar. Dentro de cada etapa, las tareas siguen ODD: RED→GREEN,
commits de unidad de trabajo, docs junto al código.

---

## Etapa 0 — Reconciliación y andamiaje (½ día)

**Objetivo**: partir de un estado sin contradicciones antes de escribir código.

- T0.1 Reconciliar `odd/tasks/multi-docente-fase2.md` con las resoluciones
  de la 7ª ronda: reescribir Specs/Tasks; la re-lectura completa de la 5ª
  ronda se reemplaza por `check/offer` + facetas (la re-lectura queda solo
  como reingreso tras fallo).
- T0.2 Crear el esquema de `docentes/*.yaml` v2 en `docentes/ejemplo.yaml.example`
  (formato final de la Etapa 3, documentado aunque aún no se cargue).
- T0.3 Confirmar `persistencia_distritos` y `max_duracion_corrida` en `config.yaml`
  (valores default documentados; lectura de config puede venir después).

**Cierre**: ODD reconciliado; ejemplo YAML versionado; suite verde.

---

## Etapa 1 — Ingesta robusta: facetas, techo y timeout (1-2 días)

**Objetivo**: cada corrida lee los distritos activos de forma segura,
medible y con límite de duración.

- T1.1 **Faceta de conteo por distrito**: antes de ingestar, una llamada
  `rows=0&facet.field=descdistrito` por corrida devuelve las cantidades
  exactas por distrito. Loguearlas (tamaño del recipiente previsto).
- T1.2 **Techo de paginación con certeza**: la cantidad de la faceta +
  tamaño de página determina las páginas exactas; detectar truncamiento
  silencioso (respuesta < tamaño pedido) y rechazo explícito. Solo con
  el techo comprobado aplicar el fallback "techo − 20 % aleatorio".
- T1.3 **Ingesta a recipiente**: bloques paginados (`start`/`rows`)
  apendizando al recipiente de la corrida; rate limiter entre bloques;
  tamaños de página aleatorizados.
- T1.4 **Deduplicación por ige**: conservar primera lectura + warning de
  severidad máxima por duplicado con datos distintos (anomalía a
  investigar, no corta la corrida).
- T1.5 **Timeout de corrida**: `max_duracion_corrida` configurable; al
  vencer, cortar y notificar por Telegram (anti-loop). Log de duración
  por distrito y por corrida.
- T1.6 Tests: faceta → páginas esperadas; truncamiento detectado;
  timeout dispara notificación; duplicado loguea sin cortar.

**Cierre**: una corrida `--lectura --docentes` de 2 distritos completa con
logs de conteo, duración y páginas; timeout probado con valor chico.

---

## Etapa 2 — Persistencia stateful y frescura con check/offer (1-2 días)

**Objetivo**: la tabla `ofertas` como fuente de verdad del estado, con
actualización barata y sin degradación ante fallos.

- T2.1 **`persistencia_distritos` en config**: lista explícita (default
  `["MERLO"]`); distritos fuera de la lista = lectura efímera (solo
  recipiente).
- T2.2 **Volcado recipiente → tabla**: al terminar la unión, insertar
  nuevos y actualizar cambios (patrón `detectar_cambios` existente);
  corrida transaccional en el sentido más seguro: la tabla nunca se
  degrada ni borra por fallo; corrida fallida reintenta sin destruir lo
  ya persistido válido.
- T2.3 **`check/offer` por lote**: encoding `idop` (base64 con `=→-`,
  `/→_`, `+→.`) sobre los `iddetalle` vigentes; validar tamaño máximo
  real del lote. Actualizar `estado` y campos de ganador.
- T2.4 **Informes de tabla ∪ recipiente**: los distritos no persistibles
  se suman al informe desde el recipiente de la corrida (ningún docente
  queda con informe vacío por no persistirse).
- T2.5 **Validación del flujo de anulación**: contrastar `check/offer`
  contra la BD para confirmar con evidencia "oferta corregida → anulada
  y recargada" (reporte, no código).
- T2.6 Tests: volcado idempotente; fallo a mitad no degrada tabla;
  check/offer parsea lote real; informe cubre distrito no persistido.

**Cierre**: corrida de mañana actualiza la tabla de Merlo +1 distrito
efímero; informe sale completo; reintento tras fallo simulado no pierde
datos.

---

## Etapa 3 — Dominio docente: loader v2 (1 día)

**Objetivo**: el YAML de docente con el formato final decidido, validado
temprano.

- T3.1 **Esquema v2**: `nombre`, `chat_id`, `distritos` (lista de objetos
  `{codigo, activo}`, máx 3; acepta strings legacy = activo true),
  `materias` (lista), `materias_modo: incluir|excluir` (vacío = todas),
  `activo`, `prioridad` (int, 1 = más importante, orden ascendente),
  campos reservados (`horarios_ocupados`, `domicilio`, `puntajes`, `cuil`).
- T3.2 **Identidad**: PK operativa = slug del archivo (validado);
  CUIL opcional, atributo único, excluido de logs e informes que no lo
  necesiten.
- T3.3 **Validación temprana**: YAML inválido → error al arrancar.
  Modo `incluir` sin ninguna materia autorizada → estado inválido del
  docente: no recibe informe + notificación de corrección (incluye
  códigos que no matcheen incumbencias conocidas). Modo `excluir` vacío
  = no excluye nada.
- T3.4 Tests RED→GREEN por regla (loader ya tiene suite de Fase 1:
  extender, no romper).

**Cierre**: `python main.py --lectura -d merlo` sin cambios (retrocompat);
loader v2 parsea el ejemplo v2 con todos los casos de validación.

---

## Etapa 4 — Embudo v2 con pipeline ordenado (1-2 días)

**Objetivo**: un solo camino de filtros con causas determinísticas.

- T4.1 **Pipeline ordenado**: materias (pre-combinación, el filtro del
  docente actúa sobre el piso global `ASIGNATURAS_AUTORIZADAS`) →
  requisito 12 hs → horarios ocupados → empalme gap < 30 min. Cada
  oferta cae con la PRIMERA causa que aplica.
- T4.2 **Filtro de materias pre-combinación**: excluir antes de combinar
  optimiza tiempos; mapeo código→nombre de cargo vía `facet.field=cargo`
  (catálogo completo con `facet.limit=-1`) cacheado.
- T4.3 **Regla 12 hs**: verificable contra `iniciooferta`/`finoferta`;
  incumplida → causa propia (error de carga recurrible, informado al
  docente).
- T4.4 **Oferta sin horario corregible**: entra elegible con descripción
  en el campo horario (el docente evidencia el error de carga).
- T4.5 **Contadores del copete**: post-filtro, particulares por docente.
  Mensaje diferenciado "sin ofertas de tus materias" cuando el filtro del
  docente vacía el resultado.
- T4.6 **Traslados haversine**: desactivado por config (módulo y tests
  conservados para reactivación).
- T4.7 Tests: cada filtro con su causa; orden respetado (una oferta que
  falla dos filtros reporta solo la primera); contadores post-filtro;
  mensajes diferenciados.

**Cierre**: embudo corre sobre oblea real de un docente de prueba y el
informe muestra causas correctas en orden.

---

## Etapa 5 — Informe y envío multi-docente (1 día)

**Objetivo**: N docentes, N informes, fallo suave, prioridad.

- T5.1 Un informe por docente agregando sus distritos activos (etiqueta
  `MERLO+MORON`); orden de generación por `prioridad` ascendente.
- T5.2 Envío por docente a SU chat_id, caption con nombre; fallo suave
  (un fallo no corta los demás); exit 0 solo si a todos les fue bien.
- T5.3 Latidos: "sin ofertas de tus materias" / API caída tras reintentos
  / notificación de corrección del docente (T3.3).
- T5.4 Timeout de corrida aplicado también al tramo informe+envío.
- T5.5 Tests: prioridad respeta orden; fallo suave; mensajes.

**Cierre**: 2 docentes de prueba reciben informes correctos y
diferenciados; sin `--docentes` el comportamiento es idéntico (verificación
diferencial contra origin/main).

---

## Etapa 6 — Puntajes: extractor de la oblea de ServaDDo (1-2 días)

**Objetivo**: automatizar `materias` y `puntajes` del YAML desde la fuente
oficial.

- T6.1 **Cliente de la oblea**: `documento`/`anio`/`listado` en base64;
  cookie anti-caché `z31tst3mp3l`; parseo en memoria; DNI/CUIL fuera de
  logs (regla crítica de la 7ª ronda).
- T6.2 **Parseo por fila** (validado contra oblea real 2027): unidad =
  `(cargoarea, rama)`; puntaje base = "Por Título"; total = celda
  "Puntaje Total" (td sin `rpi`, siguiente al `rpi="bonificante"`);
  NO agregar filas de la misma incumbencia; no asumir mapeo letra→nombre
  de rama (validación del usuario: NTI A/E/T = 38.29/39.85/42.35;
  APE 25/49.35).
- T6.3 **Volcado al YAML**: `puntajes: {<ciclo>: {materias: {codigo:
  total}}}` con clave `(incumbencia, rama)`; cotejo de códigos contra el
  catálogo de cargos de Solr.
- T6.4 **Cadencia anual**: la oblea se consulta por ciclo lectivo;
  actualización manual disparada (comando) — misma cadencia que
  distritos/materias.
- T6.5 Tests: parseo con oblea guardada como fixture SIN datos personales
  (fixture anonimizado); validación contra los pares conocidos del
  usuario.

**Cierre**: el docente de prueba tiene `puntajes` y `materias` generados
desde su oblea, coincidentes con la lectura manual.

---

## Etapa 7 — Enriquecimiento del informe con postulantes (1-2 días)

**Objetivo**: el docente ve su posición real en cada oferta.

- T7.1 **Postulantes por oferta** (`apd.oferta.postulante/select`): cantidad
  de postulantes, orden de mérito (`orden`), ganador vía `check/offer`
  (`nombreganador`, `puntajeganador`, `fechadesignacion`).
- T7.2 **Bono residencia**: comparar contra `puntaje` total (incluye
  `pun_res`); si se muestra desglose, distinguir `pun_titu` vs `pun_res`
  (+5 por distrito de residencia).
- T7.3 **Mis postulaciones**: `mis.postulaciones` por CUIL
  (`estadopostulacion:ACTIVA AND cuil:<cuil>`) → cruzar con
  `apd.oferta.encabezado` vía `fq=iddetalle:...`; en el informe, marcar
  ofertas donde el docente ya está postulado.
- T7.4 **Frescura**: indicar "datos al <fecha>" en el informe (postulantes
  tan frescos como la última corrida).
- T7.5 Sin CUIL → estas secciones se omiten con nota (limitación aceptada
  en la 5ª ronda).
- T7.6 Tests: cruce por iddetalle; bono en comparación; informe sin CUIL
  degrada con nota; fixture de postulantes anonimizado.

**Cierre**: informe del docente de prueba muestra postulantes, ganador y
sus propias postulaciones con fecha de datos.

---

## Etapa 8 — Endurecimiento y operación (1 día)

- T8.1 **Respaldo stateless**: verificar que el flujo GitHub Actions sin
  BD sigue funcionando con todos los cambios (retrocompat total).
- T8.2 **Observabilidad**: log consolidado por corrida (conteos por
  distrito, duración, páginas, duplicados ige, fallos por docente).
- T8.3 **Investigaciones abiertas registradas**: detalle de oferta
  individual (captura menor); anomalía ige duplicado (cuando aparezca);
  hipótesis de flujo ante oferta corregida (seguir validando con
  check/offer).
- T8.4 Documentación final: `IMPLEMENTACION_MULTIDOCENTE.md` actualizado
  con el estado de Fase 2.

**Cierre**: corrida real de un día completo (mañana + tarde) en el home
server con todos los docentes reales; suite completa verde; retrocompat
diferencial contra origin/main.

---

## Dependencias entre etapas

```
E0 ──► E1 ──► E2 ──► E5 ──► E8
        │      │
        └──► E3 ──► E4 ──► E5
                     │
             E6 ─────┤  (E6 puede correr en paralelo desde E3)
                     └──► E7 ──► E8
```

- E3 solo depende de E0; E4 depende de E3+E1.
- E6 (oblea) es paralelizable desde E3 (no toca el embudo).
- E7 depende de E2 (BD) y E5 (informe).
- E8 cierra.

## Riesgos transversales

- **Privacidad**: DNI/CUIL solo en memoria; excluidos de logs, PDFs que no
  los necesiten y fixtures (fixtures anonimizados obligatorios).
- **Rate limit/baneo**: faceta antes de paginar reduce llamadas; techo
  validado con certeza; re-lectura completa solo como reingreso.
- **Retrocompat**: cada etapa corre el diferencial contra origin/main; sin
  `--docentes` el comportamiento es idéntico.
