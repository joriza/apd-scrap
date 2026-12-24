# Alta de docente nuevo a Telegram

Referencias de búsqueda: alta docente, alta telegram, alta cliente, nuevo docente,
chat_id, oblea alta. Estado: referencia (no incorporado aún al flujo regular; el
usuario lo practicará con altas de docentes nuevos antes de adoptarlo).

Síntesis del flujo acordado (2026-12-26). Fuente de verdad de los datos:
oblea oficial del año vigente (2027). Patrón default: docente id 2
(MIRANDA VAZQUEZ ELIAS PATRICIO). Docente id 1 es caso especial de pruebas.

## Lado del docente (2 variantes)

### Variante A — el docente pasa su chat_id (destreza técnica mínima)

1. Busca **@userinfobot** en Telegram, manda `/start`, copia el número **Id**
   que le responde (ese es su chat_id).
2. Busca **@apd_informes_bot** (aparece como "APD Informes") y manda
   **`/start`**. Obligatorio: sin eso el bot no puede escribirle.
3. Envía al usuario: nombre y apellido + DNI + el número de Id.

### Variante B — el docente no tiene destreza (no puede pasar el chat_id)

1. Solo le pide al docente que busque **@apd_informes_bot** y mande
   **`/start`** (un único paso simple).
2. El chat_id lo obtiene el usuario, no el docente:
   ```bash
   curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates"
   ```
   Buscar el mensaje `/start` del docente: `message.chat.id` es su chat_id.
   Con el listener del bot corriendo (backlog), el alta también se ve en el
   log de "chat desconocido" sin pausar nada.
3. El DNI de la oblea sirve para identificar a la persona (no el CUIL; el DNI
   está contenido en el CUIL: `T-DDDDDDDD-V`).

## Lado del usuario (igual en ambas variantes)

1. **Oblea** (portal PID, año vigente — hoy 2027): consultar por DNI y
   registrar en el YAML:
   - `nombre` tal como figura en la oblea.
   - `distritos`: los Distritos Solicitados de la oblea (hasta 3, todos
     activos). Es el techo geográfico.
   - `materias`: las asignaturas de la oblea (techo de incumbencias).
   - La oblea es la ÚNICA fuente de verdad: si falta una materia, el docente
     reclama en la plataforma y se espera la resolución — nunca se agrega a
     mano. La oblea no informa escuelas: por default están incluidas todas
     las de los distritos seleccionados (`escuelas_excluidas` cuando exista,
     resta sobre ese universo).
2. **YAML** `docentes/<id>-<apellido_nombre>.yaml` (ej. `3-perez_maria.yaml`):
   ```yaml
   nombre: "<como figura en la oblea>"
   cuil: "<dato del docente; excluido de logs>"
   chat_id: <de la variante A o B>
   distritos: [...]
   materias: [...]
   materias_modo: incluir   # o excluir con su lista; exclusiones NUNCA se
                            # pisan al sincronizar con la oblea
   activo: true
   ```
3. **Verificación de alta en el bot**: el docente DEBE haber hecho `/start`
   al bot. Chequear con `getUpdates` que su chat_id aparece, o esperar su
   primer mensaje en el log del listener.
4. **Prueba de envío**: corrida o simulado al chat del docente y confirmar
   con él que llegó. Sin `/start`, los envíos fallan aunque el YAML esté bien.
5. **Futuro automatizable**: `fetch_oblea` (blea → nombre/distritos/materias),
   sincronización con las reglas ya decididas (oblea = techo; exclusiones son
   capa de elección y no se pisan), informe de configuración a pedido
   (`--informar-config` y `/configuracion` por bot).

## Reglas que ya están decididas (memoria)

- Año de listado de la oblea: MANUAL; el usuario avisa el cambio (vigente 2027).
- Multi-listado (regla del usuario, 2026-12-24): un docente puede estar inscripto a MÁS de un listado para el mismo año (valores del parámetro `listado` del PID: oficial, 108a, 108b, 108bfines, 108bEncierro, s108a, s108b, 108ainfine, 108binfine, encierro, fines, formacionProfesional*). El techo de incumbencias por año es la UNIÓN de todos los listados en que esté inscripto; detectar por sondeo del endpoint con el DNI. Los informes al docente (automáticos o a pedido) deben informar todos los listados del año.
- Alta default = datos de la oblea; docente id 1 es caso especial de pruebas.
- Chat_id: el docente puede pasarlo (variante A) o capturarlo el usuario
  (variante B). El CUIL/chat_id nunca se exponen en informes al docente.
