# Análisis: multi-docente (docentes/*.yaml)

Pedido del usuario 2026-12-22: "Analice las mejores posibilidades para
docentes/*.yaml multi-docente (hoy solo hay un docente)". Este documento
es SOLO análisis; no implementa nada.

## Situación actual

- Un solo docente: `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en `.env`.
- El modo lectura envía el PDF/caption a ese único chat (pipeline +
  `utils/telegram.py`).
- El filtro del informe es por distrito (Merlo hoy); sin filtro por
  materia/incumbencia.

## Opciones evaluadas

### A) `docentes/*.yaml` — un archivo por docente (la que pide el backlog)

```yaml
# docentes/izaguirre.yaml
nombre: "Jorge Izaguirre"
chat_id: 942975546
distritos: ["MERLO"]
materias: []        # vacío = todas; opcional: ["*RA", "MAT"]
activo: true
```

- Loader en `apd_scrap/docentes.py`: lista todos los YAML, filtra por
  distrito y (opcional) por incumbencia del informe del día.
- El envío itera sobre docentes activos que matcheen; el caption puede
  personalizarse con el nombre.
- Token: uno solo en `.env` (el bot es único); los chat_id NO son
  secretos (el usuario debe escribirle al bot primero para habilitar el
  chat).

Pros: escalable sin tocar código por docente; archivos versionables y
auditables; filtro fino opcional; historia limpia en git.
Contras: hay que codificar el loader + iteración de envío; el token de
BotFather sigue siendo único (un solo bot para todos).

Costo estimado: 1 unidad (loader + tests + wiring en `run_lectura`).

### B) Tabla `docentes` en apd.db

Igual que A pero persistido en la base.

Pros: consultable con SQL, integrable con el validador y backups.
Contras: mezcla configuración operativa con datos; requiere migración de
esquema y CLI de alta/baja; en modo lectura (stateless, sin BD) habría
que abrir la BD igualmente, rompiendo su espíritu.

Costo estimado: 1,5 unidades + migración. **Descartada** como opción
principal: el modo lectura hoy no toca la BD y así debe seguir.

### C) Grupos de Telegram (cero código)

El docente crea un grupo (o el usuario lo agrega a un grupo por
escuela/materia), suma al bot @apd_informes_bot, y el informe se envía al
grupo. El chat_id del grupo reemplaza al personal.

Pros: sin código nuevo; gestión 100% humana; el mismo informe sirve.
Contras: todos los miembros ven TODO el informe (sin filtro por
incumbencia); hay que pedir el chat_id numérico del grupo; menos control
de quién recibe qué.

Costo estimado: 0 unidades (solo documentación).

## Recomendación

1. **Corto plazo (hoy)**: C. Si aparece un segundo docente con interés
   general, se resuelve con un grupo: cero código, cero riesgo.
2. **Mediano plazo (2+ docentes con perfiles distintos)**: A
   (`docentes/*.yaml`), porque el filtro por incumbencia es la diferencia
   real entre docentes y C no lo soporta.
3. B queda descartada salvo que se necesite auditoría integrada con la BD.

Diseño clave a respetar en A: el envío falla suave (un docente cuyo chat
está inactivo no corta el envío a los demás), y el loop de envío no
rompe la corrida (mismo contrato actual de `send_document`).

---

## Requisitos futuros del usuario (2026-12-22, registrar para el diseño)

Al agregar más docentes, cada docente aporta SU PROPIO conjunto de:

1. **Materias de interés** (conjunto de incumbencias a filtrar).
2. **Horarios ocupados** (disponibilidad: días y franjas que NO sirven).
3. **Tiempo promedio estimado de traslado**:
   - desde su domicilio hasta cada escuela;
   - entre escuelas (para combinar más de un cargo/suplencia el mismo día).
4. **Distritos: hasta 3 por docente.** Los distritos de un mismo docente
   se tratan como **una sola unidad de búsqueda**: el embudo evalúa las
   ofertas de todos sus distritos como un único conjunto (una escuela en
   el límite de dos distritos puede competir entre sí en la selección).

Contexto: hoy hay un solo docente con 1 distrito (Merlo) por preferencia
personal de concentrar la búsqueda, NO como limitación del diseño. El
esquema (`docentes/*.yaml` o equivalente) debe contemplar desde el
principio:

- `materias: [...]`, `horarios_ocupados: {...}`, `distritos: [...]`
  (1 a 3), `domicilio` (lat/lng o referencia para estimar traslados).
- Matriz de traslados: estimación domicilio→escuela y escuela↔escuela
  (distancias/tiempos; candidato: API de georreferenciación de ABC o
  Google/OSRM). Es un dato por docente+escuela, cacheable.
- El filtro de horarios ocupados interacciona con los días/horarios de
  la oferta (campos lunes..sabado de `ofertas`): una oferta que pisa un
  horario ocupado del docente se descarta o marca como caída con causa
  específica (nueva causa en el embudo: p. ej. `horario_ocupado`).
- La unidad "distritos del docente" también aplica al reporte: un solo
  informe por docente que agrega sus distritos (no uno por distrito).

Impacto estimado: el embudo (`evaluar`) pasa de evaluar un distrito a
evaluar el conjunto del docente; el filtro de horarios y el traslado son
nuevas capas de causalidad en las caídas. Diseñar `docentes/*.yaml` con
estos campos desde el día uno para no migrar dos veces.
