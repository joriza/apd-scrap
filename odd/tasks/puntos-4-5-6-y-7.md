# Puntos 4-5-6 y partes del 7

## Specs
- S1: "necesito tener un numero de version en el proyecto... es posible versionarlo en git?" — versión visible en PDF, copete Telegram y CLI `--version`; fuente de verdad `__version__` + hash corto de commit para trazabilidad; tag git.
- S2: "Solo queda implementar reintentos crecientes hasta cierto limite cuando la api este caída" — reintentos a nivel corrida completa con espera creciente, límite por tiempo, aviso Telegram solo al agotar todos los reintentos.
- S3: Punto 6 — limpiar el directorio: PDFs de prueba, tar.gz, txts de meses ya procesados, logs viejos, `zz-no-utilizados/ejemplos_suplencia.py`. Archivar (no borrar) para no perder datos re-fetchables difícilmente.
- S4: "Realice - Mapa de reparación de ~5555 filas históricas U+FFFD" — mapa: identificación exacta de filas/campos afectados en apd.db y estrategia de reparación documentada.
- S5: "Analice las mejores posibilidades para: docentes/*.yaml multi-docente" — solo análisis con recomendación; NO implementar.
- S6: "Clarifique: LICENSE si se publica el repo" — solo aclaración/recomendación; NO crear LICENSE.

## Tasks
- T1 (S1): versión + hash de commit en pie del PDF, caption Telegram y CLI --version. commit: 4804227
- T2 (S2): wrapper de reintentos de corrida completa en run_lectura con config.yaml; override APD_LECTURA_REINTENTOS_MIN. commits: 0dc6287, 33d3426
- T3 (S3): archivo de archivos no trackeados a zz-no-utilizados/archivo-2026-12-22/ (25 archivos, sin borrado). commit: n/a (todo untracked)
- T4 (S4): mapa U+FFFD → docs/MAPA_REPARACION_UFFFD.md + iges_ufffd_reparables.txt (4403 IGEs). commit:
- T5 (S5): análisis multi-docente → docs/ANALISIS_MULTIDOCENTE.md. commit:
- T6 (S6): aclaración LICENSE → docs/PUBLICACION_GITHUB.md sección Licencia. commit:

## Log
- L1: "Realice punto 4, 5 y 6 / del punto 7 Analice las mejores posibilidades para: docentes/*.yaml multi-docente (hoy solo hay un docente). Realice - Mapa de reparación de ~5555 filas históricas U+FFFD. Clarifique: LICENSE si se publica el repo."
