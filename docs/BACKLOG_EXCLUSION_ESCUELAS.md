# Backlog: exclusión de escuelas por docente (aclaración del usuario, 2026-12-26)

> Un docente también puede excluir escuelas, indicando una lista de códigos de
> escuelas. Agregar al backlog.

## Regla de negocio

- Igual que las materias (`materias_modo: incluir|excluir`), un docente puede
  **excluir escuelas**: ofertas de esas escuelas no entran a su informe, aunque
  matcheen materias, horarios y traslados.
- Motivo típico: incompatibilidad personal con una escuela (domicilio, historia,
  preferencia). Es elección del docente, no dato de la oblea: la oblea define el
  techo de materias/distritos; la exclusión de escuelas es capa de elección,
  como la exclusión de materias (invariante: solo restringe, nunca amplía).

## Diseño propuesto

1. **YAML** (campo nuevo, opcional):

   ```yaml
   # docentes/2-miranda_elias.yaml
   escuelas_excluidas: ["0071MT0001", "0136MT0002"]
   ```

   - Lista de códigos de escuela (los mismos códigos del campo `escuela` de la
     API, ej. `0071MT0002`). Normalizar a mayúsculas y comparar con la clave de
     escuela que ya usa el embudo (`_clave_escuela`).
2. **Loader** (`apd_scrap/docentes.py`):
   - Campo `escuelas_excluidas: list[str] = []` en la dataclass `Docente`.
   - Validación: strings no vacíos; sin duplicados (warn o error a decidir).
3. **Embudo/filtro**:
   - Aplicar ANTES de `evaluar` (piso de filtro junto con el de materias) o
     dentro de `evaluar` como causa nueva (`CAUSA_ESCUELA_EXCLUIDA`) para que
     la oferta aparezca en CAÍDAS con motivo explícito — decide el usuario;
     default sugerido: que aparezca en caídas (transparente, verificable).
4. **Informe PDF**: el motivo nuevo con su etiqueta legible.
5. **Tests**: filtro aplicado, caso con/ sin exclusión, normalización de
   código, interacción con `horarios_ocupados` (una escuela excluida no
   bloquea por solape: ya no compite).
6. **Docs**: actualizar la cabecera de `apd_scrap/docentes.py` y el ejemplo
   `docentes/ejemplo.yaml.example`.

## Relacionado

- **Regla de default (aclaración del usuario, 2026-12-26)**: por defecto están
  incluidas TODAS las escuelas de los distritos seleccionados del docente; la
  lista `escuelas_excluidas` solo resta sobre ese universo. No existe lista de
  inclusion de escuelas: el default es inclusión total del distrito.
- Regla de fuente de verdad: oblea define techo de materias/distritos; las
  exclusiones (materias y escuelas) son capa de elección del docente y NO se
  pisan al sincronizar con la oblea (memoria: `oblea-fuente-verdad-materias`).
- La oblea no informa escuelas; la exclusión de escuelas es siempre carga
  manual del usuario en el YAML.

---

## Implementación (2026-12-27) — HECHA

- Campo `escuelas_excluidas` en `docentes/*.yaml` (loader v2: normalización
  a mayúsculas, sin duplicados, strings no vacíos). Ver
  `odd/tasks/escuelas-excluidas.md`.
- Filtro DENTRO de `evaluar` como causa nueva `CAUSA_ESCUELA_EXCLUIDA`
  (default elegido por el usuario: aparece en CAÍDAS con motivo explícito
  "Escuela excluida", precedencia máxima en `motivo_de`).
- Comparación por la clave del embudo (`_clave_escuela`, últimas 6 letras):
  `0071MS0002` y `MS0002` son la misma escuela.
- Una escuela excluida no compite: sale del embudo antes del bloqueo por
  solape/traslado (la `ocupacion_previa` declarada sigue siendo
  disponibilidad real del docente y no se altera).
- Seed docente 1 (Jorge Izaguirre): MS0002, MS0015, DM0457 (fuente:
  ActosPublicos EXCL congelada + decisión del usuario 2026-12-27).
