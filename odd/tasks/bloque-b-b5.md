# bloque-b-b5 — B5: suite sin conftest.py y acoplada a internals

Cierre acotado del hallazgo B5 de `docs/DISENO_BLOQUE_B.md`: centralizar
fixtures comunes en `tests/conftest.py`, eliminar fixtures autouse duplicadas
y dejar documentados los puntos de parche estables, con un piloto de inyección.

## Specs

- S1: Crear `tests/conftest.py` con fixtures nombradas (sin `autouse` global para no cambiar el cwd de toda la suite): `aislar_cwd` que encapsula `monkeypatch.chdir(tmp_path)`, y `notificador_fake` como factory compatible con `notificador_factory` de `CoreMixin`, con un fake grabador que cubra la superficie usada por los pipelines (`api_caida`, `reporte_vacio`, `sin_ofertas`, `sin_ofertas_materias`, `reporte`, `timeout_corrida`) y constructor `(logger, chat_id)`. Incluir en el docstring de `conftest.py` la lista de puntos de parche considerados estables (`apd_scrap.database.connection.sqlite`, `apd_scrap.notificador.Notificador`, `apd_scrap.reporte.generar_pdf`, `apd_scrap.pipeline.time.sleep` vía fachada `pipeline.py`).
- S2: En `tests/test_database.py` y `tests/test_modular.py`, las fixtures `autouse` locales de `monkeypatch.chdir(tmp_path)` delegan en `aislar_cwd` sin cambiar su alcance (siguen aplicando solo a esos dos archivos).
- S3: Piloto de inyección en `tests/test_lectura_docentes.py`: reemplazar los `patch("apd_scrap.notificador.Notificador", ...)` por `notificador_factory=` del pipeline cuando la aserción lo permita, conservando el comportamiento y las aserciones existentes. Si algún caso no se puede migrar sin cambiar el contrato, dejarlo documentado y mantener el test verde.
- S4: El subset `tests/test_database.py tests/test_modular.py tests/test_lectura_docentes.py` y la suite completa sin test de red quedan en verde; sin cambios en `apd_scrap/`. `ruff` limpio en lo tocado.

## Tasks

- T1 [S1] Crear `tests/conftest.py` con fixtures y docstring de puntos de parche → commit b31796c
- T2 [S2] Deduplicar autouse en `test_database.py` y `test_modular.py` → commit b31796c
- T3 [S3] Piloto `notificador_factory` en `test_lectura_docentes.py` → commit b31796c
- T4 [S4] Subset y suite completa → commit b31796c

## Log

- L1 (usuario, verbatim): «ya está completa la etapa 1? continúe en una nueva rama la siguente etapa»
- L2: Exploración de B5 con evidencia: no existe `tests/conftest.py`; fixtures autouse duplicadas en `tests/test_database.py:15-22` y `tests/test_modular.py:19-22`; parches internos documentados en la propuesta. Disposición del bloque B: acción solo al tocar el área; nada de reescribir masivamente los parches.
- L3: Implementado por worker y verificado en parent: S1-S4 cubiertos; subset 63 passed, suite completa (sin test de red) 713 passed; ruff limpio. Commit `b31796c`.
