# Plan de Revisión de Diseño de Software — APD-Scrap

**Documento reutilizable.** Define el proceso para auditar el diseño de software del proyecto
y convertir los hallazgos en un plan de etapas confirmables. Se creó a partir del pedido
verbatim registrado como L1 de `odd/tasks/design-audit-corrections.md` (auditoría de diseño
del 2026-12-23), para reutilizar el mismo esquema en futuras rondas (incluidas las rondas DRY).

---

## 1. Pedido y alcance

**Indicación base (verbatim):**

> Auditá el diseño de software (principios SOLID/GRASP, arquitectura y acoplamiento, manejo de errores, testabilidad, consistencia). Entregá hallazgos ordenados por impacto con evidencia y, para cada uno, indicá si conviene implementarlo, descartarlo con justificación o solo documentarlo — igual que las rondas DRY anteriores. Sin tocar código hasta que confirme etapas.

**Dimensiones a cubrir:**

| Dimensión | Qué observar |
| --- | --- |
| SOLID | Responsabilidad única, inversión de dependencias, interfaces segregadas, abierto/cerrado, sustitución de Liskov. |
| GRASP | Asignación de responsabilidades (Information Expert, Creator, Controller, Low Coupling, High Cohesion, Protected Variations). |
| Arquitectura y acoplamiento | Capas (scraper / pipeline / repositorios / DB / notificación / exporter / CLI), dependencias cruzadas, fachadas duplicadas, fugas de dominio entre capas. |
| Manejo de errores | Distinción error vs. vacío, excepciones silenciadas, reintentos, códigos de salida, degradación controlada, validación de entrada. |
| Testabilidad | Inyección de dependencias, lectura directa de `config.yaml`/entorno en código de dominio, sesiones HTTP reutilizables, estados globales, facilidad de RED/GREEN. |
| Consistencia | Convenciones de nombres, tipos, logging, configuración, patrones repetidos, deuda de duplicación (DRY). |

**Regla de oro:** esta revisión es **read-only**. No se modifica código, tests, configuración ni
documentos de implementación hasta que la persona usuaria confirme explícitamente las etapas.

---

## 2. Cómo ejecutar la revisión (fases)

1. **Inventario y orientación**
   - Leer `docs/ESTADO_DEL_PROYECTO.md`, `docs/PLAN_ETAPAS.md` y el último `odd/tasks/*.md` relevante.
   - Mapear módulos de `apd_scrap/`, entrypoints (`main.py`), tests y scripts.
   - Identificar rondas previas (`odd/tasks/design-audit-corrections.md`, `odd/tasks/design-block-*.md`, `odd/tasks/refactor-pipeline.md`) para no repetir hallazgos ya cerrados.
2. **Recolección de evidencia**
   - Cada hallazgo debe citar ruta relativa y línea(s): `apd_scrap/ruta.py:123` o rango `:120-145`.
   - Preferir evidencia verificable: llamadas duplicadas, lectura directa de config, SQL en capa equivocada, excepciones genéricas, `Session()` por llamada, imports cruzados, ausencia de tests.
   - No afirmar un hallazgo sin `path:line`; si no hay evidencia suficiente, no es hallazgo.
3. **Clasificación por impacto**
   - Asignar severidad **Alta / Media / Baja** con el criterio de la sección 4.
   - Ordenar los hallazgos de mayor a menor impacto (no por facilidad ni por archivo).
4. **Disposición por hallazgo**
   - Asignar una única disposición: **Implementar**, **Descartar** o **Solo documentar** (sección 5).
   - Toda disposición lleva justificación explícita; "Descartar" exige motivo técnico o de costo/beneficio.
5. **Propuesta de etapas**
   - Agrupar los hallazgos con disposición "Implementar" en etapas pequeñas, revisables y con pausa entre ellas.
   - Cada etapa indica: objetivo, hallazgos incluidos, archivos esperados, verificación prevista y orden recomendado.
6. **Entrega y espera**
   - Presentar el informe de hallazgos + plan de etapas en la respuesta.
   - **Pausar** y pedir confirmación. No avanzar a implementación sin aprobación de etapas.

---

## 3. Formato obligatorio de hallazgo

Cada hallazgo se documenta con esta ficha:

```markdown
### H<N> — <título corto>

- **Dimensión:** <SOLID | GRASP | Acoplamiento | Errores | Testabilidad | Consistencia>
- **Impacto:** <Alta | Media | Baja>
- **Evidencia:** `ruta/archivo.py:NN` (y `ruta/otro.py:NN` si aplica)
- **Problema:** <qué está mal, en 1-3 oraciones>
- **Riesgo / consecuencia:** <qué se rompe, cuesta o no se puede probar>
- **Disposición:** <Implementar | Descartar | Solo documentar>
- **Justificación:** <por qué esa disposición; en Descartar, motivo concreto>
- **Etapa sugerida:** <E<N> | N/A>
- **Verificación:** <test o chequeo esperado; en documentar/descartar, "N/A">
```

El informe final se ordena por **Impacto** y se acompaña de una matriz resumen:

| ID | Hallazgo | Dimensión | Impacto | Disposición | Etapa |
| --- | --- | --- | --- | --- | --- |

---

## 4. Criterio de impacto

- **Alta:** afecta corrección del pipeline, integridad/persistencia de datos, contratos entre
  capas, distinción error/vacío, o bloquea testabilidad/CI; el defecto es difícil de detectar
  o de deshacer.
- **Media:** acoplamiento que obliga a tocar varios módulos por un cambio, duplicación de lógica
  de dominio, configuración leída fuera de `Config`, inconsistencias de logging/manejo de errores.
- **Baja:** prolijidad, nombres, código muerto aislado, documentación, mejoras cosméticas sin
  efecto funcional.

Empate entre hallazgos: primero el de mayor riesgo funcional/datos, luego el de mayor beneficio
de testabilidad.

---

## 5. Reglas de disposición

- **Implementar:** el problema tiene evidencia clara, la corrección es acotada y verificable con
  test/chequeo; entra en una etapa.
- **Descartar:** la corrección no compensa su costo, introduce acoplamiento nuevo, rompe
  contratos que otros consumen, o la solución actual es intencional y justificada. Dejar el motivo.
- **Solo documentar:** el hallazgo es real pero no conviene cambiarlo ahora (fuera de alcance,
  decisión de producto pendiente, alto riesgo sin necesidad inmediata). Documentar ubicación,
  racional y condición para revisarlo.

Una disposición no es definitiva hasta la confirmación de la persona usuaria; las etapas de
"Implementar" se ejecutan recién tras su aprobación.

---

## 6. Plantilla de etapas (para el documento ODD de la ronda)

Cuando la persona usuaria confirme, crear `odd/tasks/design-audit-<fecha>.md` con la estructura
ODD estándar (`## Specs`, `## Tasks`, `## Log`) y registrar el pedido verbatim como `L1`.
Cada etapa se ordena como:

1. **E<N> — <nombre>**: hallazgos `H#`, objetivo, archivos esperados, verificación y pausa al cerrar.
2. Aplicar test-first cuando corresponda un cambio de comportamiento; actualizar docs/ayuda si
   cambia un comando u opción.
3. Tras cada etapa: informar lo realizado, la verificación observada y lo que se hará en la
   siguiente; frenar hasta nueva confirmación.
4. Registrar en el `## Log` el commit de cada etapa y cualquier decisión/degradación.

---

## 7. Delegación a subagentes y ramas de trabajo

**Preservar el contexto principal.** Durante la revisión y la implementación por etapas, delegar a
subagentes todo el trabajo que no requiera decisión humana ni coordinación de alto nivel:

- **Exploración y mapeo** del código (inventario de módulos, búsqueda de patrones, lectura de
  archivos extensos) → subagente `gentle-ai-explore` con handoff acotado (~2k tokens) y evidencia
  `path:line`; el hilo principal solo recibe el resumen y hace una spot-check.
- **Verificación independiente** de etapas de alto riesgo o de cambios amplios → subagente
  `gentle-ai-verify`, que lee el documento ODD y devuelve veredicto por `S#`.
- **Implementación delegable** de una etapa/unidad de comportamiento acotada → worker
  (`gentle-ai-worker`/`worker`) con `## Allowed edit surfaces` explícitas y `Spec: odd/tasks/<doc>.md, T<n>`.
- **Análisis de evidencia** (correr linters, tests, búsquedas) → delegar y traer solo conteos,
  errores relevantes y rutas; nunca volcar logs extensos al hilo principal.
- Reglas: escritores solo con superficies de edición disjuntas; no delegar exploración de archivos
  que el hilo principal igual va a leer; registrar qué subagente cubrió cada parte y unificar en
  el informe final. Si un subagente no está disponible, fallback inline y se informa.

**Ramas de trabajo para simplificar RDD.** Cuando la ronda implique cambios que se revisarán con
RDD (varias áreas, varias etapas o más de un slice):

- Si se está en la rama por defecto, crear primero una rama de feature (p. ej.
  `docs/design-audit-<fecha>` o `refactor/design-audit-<fecha>`) antes del primer commit.
- Cuando las etapas sean independientes o se quieran slices RDD aislados, usar ramas/worktrees
  dedicados por slice (registrar el worktree en la sesión) y committear cada etapa/unidad de
  trabajo como slice revisable (~400 líneas cambiadas), con tests y docs en el mismo commit.
- Cada rama/worktree debe partir del estado vigente, tener una única responsabilidad y cerrarse
  con PR/merge según decisión de la persona usuaria; la rama principal no se contamina con trabajo
  a medio confirmar.
- Registrar en el `## Log` del documento ODD la rama o worktree usado y el commit de cada etapa.

## 8. Checklist de cierre de la revisión

- [ ] Cada hallazgo tiene evidencia `path:line` verificable.
- [ ] Cada hallazgo tiene impacto, disposición y justificación.
- [ ] Hallazgos ordenados por impacto descendente.
- [ ] Duplicados con rondas previas identificados y no re-auditados.
- [ ] Etapas propuestas incluyen verificación concreta.
- [ ] No se tocó código ni configuración durante la revisión.
- [ ] Se pidió confirmación de etapas antes de implementar.

---

## 9. Antecedentes

- `odd/tasks/design-audit-corrections.md` — auditoría de diseño 2026-12-23 (hallazgos H1–H9,
  etapas implementadas H2, H1+H4, H3, H5, H6, H8; H7 y H9 solo documentados).
- Rondas DRY previas y bloques de diseño en `odd/tasks/design-block-a.md`,
  `odd/tasks/design-block-b.md`, `odd/tasks/design-refactor.md`.
