# Implementación: traslados haversine (port de ActosPublicos)

Port del modelo probado de ActosPublicos (`herramientas/coords.py`) a
apd-scrap, feature `port-traslados` (ODD: odd/tasks/port-traslados.md).

## Componentes

### apd_scrap/traslados.py
- `escuelas_coords.json` (raíz, versionable): `domicilio` (lat/lng, editable
  sin tocar código, con respaldo en constante) + `escuelas` (clave = código
  de 6 letras `DM0453`/`MS0059`; la API trae `0136DM0453` y el módulo
  normaliza con el sufijo).
- `haversine_km()`: distancia en línea recta.
- `traslado_min(km)`: modelo calibrable — 40 km/h nominal + 3 min base ×
  recargo de tráfico 2.0 (usuario 2026-12-17: tiempo real = doble del
  nominal bajo tráfico urbano).
- `traslado_entre(esc1, esc2)`: misma escuela → 0 (empalme viable si no
  solapa); escuela sin coords → None (fallback al proxy).
- JSON corrupto no corta el análisis: respaldo + aviso en el log.

### Seed (T2)
`escuelas_coords.json` inicial: 82 escuelas (DM/MS) de ActosPublicos.
Faltan coords para escuelas de otros partidos (AE, AM, AT, DC, PP...):
para esas, el embudo conserva el proxy de hueco de reloj de 30 min.

### Embudo conectado (T3)
`evaluar(ofertas, ..., traslados=traslado_entre)`:
- misma escuela: traslado cero, empalme viable si no solapa (regla de
  actos públicos, ya existente — ahora con comparación por clave de
  escuela, no por string completo);
- escuelas distintas: caída `CAUSA_TRASLADO_INSUFICIENTE` ("Traslado
  insuficiente") cuando `traslado_estimado > hueco_disponible`;
- sin coordenadas para el par: comportamiento previo
  (`CAUSA_TRASLADO_MENOR_30`, hueco < 30 min);
- precedencia de motivo sin cambios: solape > traslado > ilegible.

Comparación de escuelas ahora normalizada por clave (últimas 6 letras):
"0136DM0001" y "0999DM0001" son la misma escuela.

### Ocupación previa del docente (T4)
- `docentes/*.yaml` acepta `escuela_actual` (opcional) y `horarios_ocupados`
  (día → franja "08:00-12:00" o lista [(inicio_min, fin_min)]).
- El pipeline arma la ocupación y la inyecta en `evaluar(...,
  ocupacion_previa=...)`: bloquea solapes y traslados como si fuera una
  oferta ya elegida, pero **no aparece en el informe**.
- Efecto: una oferta en la misma escuela del cargo actual con solape cae
  como `SOLAPE_MISMA_ESCUELA`; en escuela distinta con hueco insuficiente
  cae por traslado; con hueco amplio queda elegible.

## Mantenimiento de coordenadas
Editar `escuelas_coords.json` a mano (lat/lng por escuela) o copiar
nuevas entradas desde ActosPublicos. Los supuestos del modelo
(KM_POR_HORA, MIN_BASE, RECARGO_TRAFICO) son constantes calibrables en
`apd_scrap/traslados.py`.

## Futuro (no implementado)
- Georreferenciación automática de escuelas sin coords (script de alta).
- Banda de color por distancia al domicilio (piloto de ActosPublicos).
- Puntajes por materia con vigencia por ciclo (multi-docente).
