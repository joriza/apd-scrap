# Implementación: Fase 2 multi-docente (estado 2026-12-24)

Extensión multi-docente de docs/IMPLEMENTACION_MULTIDOCENTE.md (Fase 1),
implementada en `feat/multi-docente` según docs/PLAN_FASE2_ETAPAS.md
(decisiones: docs/ANALISIS_MULTIDOCENTE_FASE2.md, 7 rondas).

## Qué se implementó (etapas 0-5 y 7; 6 salteada)

- **Etapa 0**: ODD reconciliado (7ª ronda), ejemplo YAML v2, defaults de
  config (`persistencia_distritos`, `max_duracion_corrida_min`,
  `traslados_activos`).
- **Etapa 1 — Ingesta robusta**: faceta de conteo por distrito (1 llamada
  liviana), ingesta en bloques paginados con tamaños aleatorios ±10 %,
  techo de paginación detectado con certeza (fallback techo − 20 %),
  deduplicación por ige (primera lectura + warning de inconsistencia
  severa), guardia de tiempo por corrida (`max_duracion_corrida_min`) con
  notificación Telegram y sin reintento.
- **Etapa 2 — Persistencia stateful**: `apd_scrap/stateful.py` — volcado
  recipiente→tabla por distrito con fallo suave (la tabla nunca se degrada
  ni borra), `persistencia_distritos` en config, informes de
  tabla ∪ recipiente, cambios de estado con patrón detectar_cambios.
- **Etapa 3 — Loader v2** (`apd_scrap/docentes.py`): distritos objetos
  {codigo, activo} (+ strings legacy), `materias_modo: incluir|excluir`
  (docente con modo incluir explícito sin materias = error temprano),
  `prioridad` (ascendente; sin prioridad al final), `cuil` opcional (nunca
  logueado), chat_id 0 = pendiente, `horarios_ocupados` v2
  (desde/hasta/escuela/materia por día).
- **Etapa 4 — Embudo v2** (`apd_scrap/embudo.py`): pipeline ordenado
  materias → 12 hs → horarios → gap 30 min con UNA causa por oferta;
  `materias_efectivas` (filtro del docente pre-combinación sobre el piso
  global); regla 12 hs (`CAUSA_PUBLICACION_12HS`, fail-open si fechas no
  verificables; formato real ISO-Z parseado); oferta sin horario
  corregible → ELEGIBLE con marca (`_horario_ilegible`); "Incompatibilidad
  Horaria" como motivo de solape; traslados haversine OFF por config.
- **Etapa 5 — Informe/envío**: PDF con escuela completa, último campo +15
  mm, "SIN HORARIO (error de carga - recurrible)"; docente duplicado
  unificado (izaguirre.yaml → 1.yaml); diferencial vs origin/main sin
  diferencias.
- **Etapa 7 — Enriquecimiento**: `apd_scrap/enriquecimiento.py` — columna
  "Postul." (cantidad de postulantes) y ganador vía check/offer (un
  llamado por corrida); copete con "datos al \<fecha\>"; mis.postulaciones
  (ya postulado) PENDIENTE de sesión.

## Verificación con datos reales (simulaciones 2026-12-24)

Envíos reales al chat de izaguirre con ofertas DESIGNADA simuladas como
Publicada (fechas 2026-12-16 y 2026-12-11 de la BD): embudo con
whitelists y ocupaciones reales, elegibles/caídas coherentes, PDFs
revisados por el usuario (ajustes visuales aplicados).

## Endpoints en uso (ver docs/ANALISIS_MULTIDOCENTE_FASE2.md)

- `apd.oferta.encabezado/select` (Solr: ofertas, facetas, fq)
- `apd.oferta.encabezado/check/offer/` (estados+ganador por lote; sesión
  SSL legacy SECLEVEL=1 dedicada)
- `apd.oferta.postulante/select` (postulantes; pun_res = bono residencia)
- Oblea de ServaDDo (puntajes): EXTRACTOR PENDIENTE — el endpoint no
  responde entre 01:00-05:00 y aplica rate-limit; parseo por fila
  (incumbencia, rama) ya especificado y validado.
- mis.postulaciones: PENDIENTE — requiere sesión del docente (302 → login).

## Uso

```bash
python main.py --lectura --enviar --docentes   # docentes/*.yaml
python main.py --lectura --enviar -d merlo     # modo single heredado
```

Config relevante (config.yaml): `persistencia_distritos`,
`max_duracion_corrida_min` (120), `traslados_activos` (false),
`envios_suspendidos` (false; ver `docs/IMPLEMENTACION_SUSPENSION_GLOBAL.md`).
