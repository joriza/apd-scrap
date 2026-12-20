# Refactor de diseño según auditoría (5 etapas)

Refactor de diseño de apd-scrap por etapas, corrigiendo los hallazgos de la auditoría de software (SOLID/GRASP, acoplamiento, manejo de errores, testabilidad), sin cambios funcionales observables.

## Specs

- S1: "solucione por etapas, cada correccion en el orden que considere el mas adecuado." — resolver los hallazgos de la auditoría en etapas separadas, cada una con su commit.
- S2: Etapa 1 — whitelist de nombres de tabla en `get_count` (hallazgo 4: interpolación de `table_name` en `connection.py`).
- S3: Etapa 2 — ciclo de vida único de conexión: los métodos no abren/cierran la conexión; el context manager es el dueño (hallazgo 3).
- S4: Etapa 3 — excepciones tipadas en vez de `None`/`0`/`bool` como canal de error; chequeo de retornos en `main.py` (hallazgos 2 y 9).
- S5: Etapa 4 — separar `DatabaseConnection` en repositorios (ofertas/postulantes/esquema) y mover el masking de CUIL a dominio (hallazgo 1).
- S6: Etapa 5 — extraer pipeline de `main.py`, excepciones específicas en exportación, inyección de sesión en el scraper (hallazgos 5, 6, 7).
- S7: Sin cambios funcionales observables: la CLI, los códigos de salida en éxito y los datos persistidos se mantienen idénticos.

## Tasks

- T1 [S2] whitelist de tablas en get_count + test RED→GREEN → commit 088cc02
- T2 [S3] dueño único de la conexión en DatabaseConnection + tests → commit 90e60d4
- T3 [S4] excepciones tipadas (FetchError/SchemaError/...) y chequeos en main → commit a049a45
- T4 [S5] split en repositorios + masking de CUIL fuera de connection → commit 402795f
- T5 [S6] pipeline en main, excepciones de export, inyección de session → commit 7d98584
- T6 [S7] verificación final: suite 242 passed + paridad CLI (stdout/stderr/exit idénticos vs HEAD previo en --help, -d sin valor, --export-format inválido) → verificada en el cierre

## Cierre

Refactor completado: 5 etapas, commits 088cc02, 90e60d4, a049a45, 402795f, 7d98584. Sin cambios funcionales observables (S7 verificado). Reducción: connection.py 777→342 líneas; main.py 134→72 líneas como adapter; queries en repositories.py. Deuda documentada: fetch_postulantes mantiene contrato Optional para actualizar_postulantes.py; falsos positivos de scanner (SQL estático parametrizado) sin cambios.

## Log

- L1: «Auditá el diseño de software del proyecto en modo lectura: SOLID/GRASP, acoplamiento entre módulos, manejo de errores, nombrado, complejidad y testabilidad. Hallazgos ordenados por impacto con evidencia path:línea y corrección propuesta, sin modificar código.» — auditoría entregada con 9 hallazgos.
- L2: «solucione por etapas, cada correccion en el orden que considere el mas adecuado.» — autorizada la implementación por etapas.
