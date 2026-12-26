# Backlog: ingesta regular sobre la unión de distritos de todos los docentes

> Disposición del usuario (2026-12-27): al backlog — insume mucho tiempo.

> Pedido del usuario (2026-12-26): la ingesta regular debería tomar en cuenta
> los distritos que suman todos los docentes registrados, **aunque estén
> como inactivos** — todos los distritos declarados de los docentes.

## Regla de negocio

- La unión de `distritos_declarados` de todos los YAML activos en
  `docentes/` define el set de distritos a ingestar en la corrida regular.
- Se incluyen los distritos **inactivos** (declarados en la oblea pero
  desactivados en el YAML): la historia de estados es irrecuperable si no se
  ingesta desde el día uno; reactivar un distrito después no reconstruye el
  pasado (caso real: IGE 4450020/4450016, cuya etapa Publicada anterior al
  2026-12-21 no quedó registrada en `estado_historico`).
- NO se incluyen distritos que ningún docente tenga declarado (los otros
  ~120 de la provincia): consumo innecesario de la API sin aporte al servicio.

## Justificación

1. Costo marginal despreciable: ingesta incremental por distrito, segundos.
2. Los "inactivos" son transitorios (oblea = techo); sin huecos al reactivar.
3. Enriquecimiento y análisis (ganadores, postulantes) dependen de la
   completitud de `estado_historico` por distrito.
4. Coherente con la regla de alta: distritos vienen de la oblea (techo del
   docente); la ingesta cubre el techo de todos los docentes registrados.

## Diseño propuesto

### Estructura de niveles de la ingesta (definida 2026-12-26)

1. **Ofertas nuevas**: primer registro de ofertas no vistas — fija el inicio
   de su ventana en `estado_historico` (irrecuperable si se pierde). Hoy:
   `--incremental`.
2. **Ofertas existentes**: refresco de encabezado/estado de lo ya registrado
   (+ ganador si cambió). Hoy: `--detectar-cambios` →
   `pendientes_cambio_estado.txt`.
3. **Postulantes**: actualización por IGE con pausas anti-baneo. Hoy:
   `actualizar_postulantes.py --lista-iges`.

**Tiempos medidos/estimados** (unión de 3 distritos):

| Nivel | Estimado |
|---|---|
| 1. nuevas | ~1-3 s |
| 2. existentes | ~4-6 s (refresco completo MERLO medido: 3,0 s / 13.538 ofertas) |
| 3. postulantes | 0 s (sin pendientes) a ~5-15 min (pico, proporcional a IGE cambiados, ~2 s/IGE por pausas anti-baneo) |

**Decisión**: niveles 1+2 en UNA sola corrida (la misma respuesta de API
alimenta ambos; separarlas duplica llamadas y crea el estado intermedio
peligroso "existentes actualizadas sin registrar nuevas"). La separación es
solo conceptual/métrica (nuevas vs cambiadas vs postulantes: tres números
que alimentan la validación E). Nivel 3 encadenado: corre solo si el archivo
de pendientes tiene IGE a revisar.

### Modo `--docentes-ingesta`
   - Lee `docentes/*.yaml`, calcula la unión de `distritos_declarados`
     (activos + inactivos, código normalizado a mayúsculas).
   - Corre la ingesta incremental por cada distrito de la unión
     (reutiliza el loop de `pipeline.run()` con `--incremental`).
   - Log de arranque: `"Ingesta regular: distritos MERLO, MORENO,
     ITUZAINGO (unión de 2 docentes)"`.
2. Complementa la tarea programada (cron/tarea Windows) discutida en
   `docs/BACKLOG_SEGURIDAD_TELEGRAM.md` (token) y el plan VPS: la
   programación diaria queda amarrada a los YAML — alta un docente nuevo →
   su distrito entra a la ingesta siguiente sin tocar la tarea.
3. Interacción con la programación: mientras el sistema corra en la PC
   local, tarea de Windows diaria con `--docentes-ingesta`; al migrar a VPS,
   cron con el mismo comando.
4. Consideración estacional: durante el pico (marzo-abril) evaluar dos
   corridas diarias alineadas con los cierres APD (7:30 y 10:30); en temporada
   baja, una basta.

## Sincronización principal↔secundario por dumps (definida 2026-12-26)

Regla de oro: la ingesta corre en UNA sola máquina (principal); las demás son
lectores. La BD nunca viaja por Git del proyecto (`.gitignore`: `*.db`).

**Pieza ya existente**: `backup.py` tiene `pushear_backup()` → repo privado
`github.com/joriza/apd-backup.git`, solo si el hash SHA-256 del dump cambió
(sin commits vacíos). Medido: dump 13,3 MB comprimido / 75,3 MB SQL / genera
6,2 s / restaura 2 s (CLI `.read`) / 42.159 ofertas + 21.982 estados
íntegros.

**Cadena en el PRINCIPAL** (hoy: la PC; después: home server):

1. Ingesta niveles 1+2 → nivel 3 si pendientes.
2. `--backup` → dump en `backups/`.
3. `pushear_backup` → repo privado (solo si hash cambió).

**Cadena en el SECUNDARIO** (hoy: home server), ENCENCHADA a su tarea
periódica EXISTENTE de `git pull` de código (sin scheduler nuevo):

1. `git pull` código (ya existente).
2. `git pull` del clon de `backups/repo` (agregar; usar `fetch` +
   `reset --hard origin/main` para clon de solo-lectura a prueba de estados
   raros).
3. ¿hash del dump más reciente ≠ hash marcado? → restaurar (`sqlite3 .read`)
   y actualizar la marca; si no, terminar.
4. Marca: tabla `meta_sincronizacion` en la BD (hash del último dump
   restaurado) — sin ella cada corrida restauraría lo mismo encima.
5. Restauración con la versión de código YA actualizada (pull de código
   primero).

**Modos de restauración en el secundario (decidir):**

- (a) Automática completa sobre `apd.db`: cómoda; disciplina requerida —
  nunca dejar en la BD local nada propio sin dump previo.
- (b) A archivo separado `apd_remota.db` (RECOMENDADA en fase actual): el
  pull trae el dump y lo restaura al archivo remota; la BD de experimentos
  local queda intacta y siempre hay una remota fresca para simulados. El
  comando `--restaurar <dump.sql.gz>` (auxiliar a construir) descomprime y
  ejecuta con el CLI.

**ADVERTENCIA de inversión de roles (checklist de migración)**: esta cadena
asume que el secundario NO ingesta. Al migrar (server → principal, PC →
secundario) hay que APAGAR la cadena restauradora en el server y encender la
inversa en la PC — si no, un dump viejo pisaría la BD que el server ingesta
por sí mismo, perdiendo ventanas de estado nuevas. El mismo script sirve en
ambos lados; cambia quién lo corre.

**Lo único a construir**: script orquestador de la cadena (pulls + hash +
restore) y el comando `--restaurar`; el resto existe.

## Tests

- Unión correcta con docentes activos + distritos inactivos.
- Distrito duplicado entre docentes se ingesta una sola vez.
- YAML sin `distritos_declarados` no rompe la unión.
- Corrida incremental por distrito (no re-descarga lo existente).

## Relacionado

- `docs/ALTA_DOCENTE_TELEGRAM.md` (alta por oblea: distritos = techo).
- Memoria: `oblea-fuente-verdad-materias`, `oblea-anio-listado-manual`.
- La lectura multi-docente (`--docentes --lectura`) sigue usando solo los
  distritos ACTIVOS de cada docente para los informes — esta feature es solo
  para la INGESTA (historia), no cambia los envíos.
