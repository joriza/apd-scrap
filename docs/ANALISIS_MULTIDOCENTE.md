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

## Distritos compartidos entre docentes (2026-12-22, usuario)

Los distritos pueden repetirse entre docentes. Regla acordada:

1. **Inclusión**: basta con que UN docente elija un distrito para que ese
   distrito se incluya en el conjunto de ingesta/verificación.
2. **Deduplicación de la ingesta**: la API se consulta UNA sola vez por
   distrito, sin importar cuántos docentes lo eligieron. La ingesta y la
   verificación de ofertas son POR DISTRITO (conjunto = unión de los
   distritos de todos los docentes activos).
3. **Embudo por docente**: el embudo NO es por distrito sino POR DOCENTE:
   se arma sobre los datos ya ingestados del conjunto de distritos que
   eligió ese docente (1 a 3), aplicando sus filtros propios (materias,
   horarios ocupados, traslados). Varios docentes del mismo distrito
   generan embudos independientes sobre los mismos datos ingestados.

Diagrama de flujo: docentes → unión de distritos → ingesta 1 vez por
distrito → embudo por docente (sobre sus distritos + sus filtros) →
informe por docente.

Consecuencia de diseño: la capa de INGESTA queda desacoplada de los
docentes (los distritos a ingestar se derivan del conjunto de docentes
activos); la capa de EMBUDO se parametriza por docente. Hoy el flujo ya
está cerca de esto: la ingesta lee ofertas por distrito y `evaluar()` es
una función pura sobre los docs — solo falta el paso "unión de
distritos" y el loop de embudos por docente.

## Puntajes por materia y escalafón del docente (2026-12-22, usuario)

Otras variables a contemplar (afectan al embudo y al informe):

1. **Puntaje por materia, por docente.** Para cada docente, cada materia
   tiene un puntaje distinto: se compone de varios parciales
   (título, antecedentes, residencia — hoy `pun_titu`, `pun_res`,
   `puntaje` en la tabla postulantes son ejemplos de esa composición).
   Diseño: en `docentes/*.yaml`, una tabla `puntajes` claveada por
   código de materia (ej. `*RA: 78.5, MAT: 82.0`) con los parciales que
   hagan falta (`titu`, `res`, ...), no solo el total. Los parciales
   importan porque el orden de mérito de la API puede desempatar por
   componentes, no solo por el total.

2. **Escalafón del docente en el informe de Publicadas.** Al consultar
   las ofertas Publicadas, para cada oferta postulable indicar:
   - si el docente YA está postulado: su **puesto real** en el
     escalafón (posición de su cuil dentro de `postulantes` de esa
     oferta, ordenada por el criterio de mérito de la API: `orden` /
     `prioridad` / `puntaje`);
   - si NO está postulado: **simulación de puesto**: en qué posición
     quedaría insertando su puntaje de esa materia entre los postulantes
     actuales (contar cuántos superan su puntaje + 1).
   - Mostrar también el tamaño del listado (N postulantes) para que el
     puesto tenga contexto (ej. "puesto 7 de 45").

Datos necesarios: puntaje por materia del docente (punto 1) + tabla
`postulantes` con `puntaje`/`orden` por oferta (ya disponible). El
cálculo es local, sin llamadas extra a la API.

Impacto en el informe: el copete/PDF puede incluir por oferta elegible
una columna "puesto" (real o simulado, marcado con *). Es información
accionable para decidir si tomar la suplencia o dejar pasar la oferta.

## Ciclo de vigencia de los puntajes por materia (2026-12-22, usuario)

La lista de materias y puntajes del docente **cambia una vez al año,
alrededor de agosto**, y **rige para el ciclo lectivo siguiente** (en
2026 rigió desde el 1 de marzo; para 2027 aún no hay fecha exacta).

Reglas de actualización acordadas:

1. **El usuario indica cuándo actualizar** la lista de materias/puntajes
   (el dato nuevo se toma del endpoint de la plataforma web, ver
   secciones anteriores sobre cómo identificarlo con DevTools).
2. Alternativa automática: actualizar **ante la primera postulación
   observada luego de la fecha en que se formaliza el cambio** (si se
   llega a conocer esa fecha; el usuario la informará).
3. Implicancia de diseño: la tabla `puntajes` del `docentes/*.yaml`
   necesita **vigencia por ciclo lectivo** — guardar la lista vieja y la
   nueva con su fecha de vigencia (ej. `puntajes_2026`, `puntajes_2027`
   con `vigente_desde: 2027-03-01`), porque entre agosto y el inicio del
   ciclo siguiente conviven dos listados y las postulaciones del ciclo
   en curso siguen rigiéndose por el puntaje viejo hasta el cambio
   formal.
4. Para 2027 la fecha exacta de vigencia no se conoce: dejar el campo
   `vigente_desde` opcional/actualizable, con default manual del usuario.

## Pendiente del usuario (2026-12-22)

- El usuario buscará él mismo el endpoint de puntajes por docente con el
  método DevTools (como ya hizo con el de postulaciones; la API tiene
  poca documentación). Cuando lo traiga, armar el cliente Python y la
  generación automática de la tabla `puntajes` del docentes/*.yaml.
