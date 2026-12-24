# port-traslados

Port del modelo de traslados de ActosPublicos a apd-scrap: coordenadas lat/lng por escuela, distancia haversine y tiempo de traslado calibrado, conectado al embudo (reemplaza el proxy de hueco de reloj de 30 min para escuelas distintas). Misma escuela = traslado cero (regla ya existente, se conserva).

## Specs

- S1: (usuario, 2026-12-23) «Es que si una oferta se abre en la misma escuela donde ya trabaja, el traslado es cero y por lo tanto, si no hay superposición horaria es posible tomarlo. Eso es algo que el proyecto de actos públicos contempla.» + «las escuelas tienen coordenadas latitud y longitud. Estimando tiempos de traslado según la distancia en línea recta.» — verificado: implementado en ActosPublicos/herramientas/coords.py + embudo_actos/embudo.py; se porta a apd-scrap.
- S2: Módulo de traslados en apd_scrap: haversine_km, traslado_min (modelo calibrable de ActosPublicos: velocidad nominal + demora base + recargo de tráfico), carga/guardado de escuelas_coords.json (lat/lng por escuela, domicilio del docente con respaldo), tolerante a JSON corrupto (respaldo + aviso, no corta el análisis).
- S3: El embudo estima el traslado entre escuelas distintas con la distancia haversine y traslado_min; la regla de caída pasa de "hueco de reloj < 30 min" a "traslado estimado > hueco disponible". Misma escuela: traslado cero, regla sin cambios. Escuela sin coordenadas: se conserva el comportamiento anterior (proxy de hueco) con advertencia.
- S4: Coordenadas de escuelas de Merlo: seed inicial desde el JSON de ActosPublicos si coincide la escuela; herramienta para georreferenciar las que falten.
- S5: La ocupación previa del docente (horarios_ocupados de docentes/*.yaml, y su escuela si la tiene) entra al embudo como pseudo-oferta: una oferta en la misma escuela con solape cae por SOLAPE_MISMA_ESCUELA; en escuela distinta se aplica el traslado estimado.

## Tasks

- T1 (S2): apd_scrap/traslados.py (port de coords.py) + tests RED→GREEN. commit: 4cbaa83
- T2 (S4): seed de escuelas_coords.json + georreferenciación de faltantes. commit: a84f135
- T3 (S3): embudo con traslado haversine (fallback proxy sin coords) + tests. commit: 0853a6e
- T4 (S5): pseudo-oferta de ocupación del docente en run_lectura_docentes + tests. commit: 8279a61
- T5: docs (IMPLEMENTACION_TRASLADOS.md). commit:

## Log

- L1 (usuario, 2026-12-23): «Si. arranque.» — tras la verificación de que el modelo de traslados existe en ActosPublicos y no fue portado a apd-scrap.
- L2: T2 quedó como seed fijo (82 escuelas DM/MS de ActosPublicos); la georreferenciación de faltantes (otros partidos) queda documentada como mantenimiento manual/futuro (L1 del doc IMPLEMENTACION_TRASLADOS).
- L3: Slice: 4 commits (4cbaa83, a84f135, 0853a6e, 8279a61). Suite 433 passed. Comparación de escuelas normalizada por clave de 6 letras (efecto colateral documentado).
- L4: Feature completa (T1-T4 + docs). Push/PR: decisión del usuario.
- L5 (2026-12-23, usuario): «Mi domicilio y las escuelas donde ocupo el tiempo tambien está en el proyecto de actos publicos.» — esquema horarios_ocupados extendido a bloques {dia, horario, escuela} (formato dict legacy sigue válido); _ocupacion_docente agrupa por escuela (un día puede aportar franjas a dos escuelas); creado docentes/izaguirre.yaml con los 11 bloques reales y escuelas con coords verificadas. chat_id queda 0 hasta que el usuario lo complete (escritura de .env bloqueada por política).
