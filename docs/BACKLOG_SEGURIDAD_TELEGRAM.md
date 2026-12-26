# Backlog: seguridad del bot de Telegram

> Disposición del usuario (2026-12-27): al backlog. Todavía son pruebas
> internas; regenerar el token al lanzar pruebas públicas.

## Pendiente 1 — Regenerar token del bot @apd_informes_bot (pedido del usuario, 2026-12-26)

> Colocá en backlog regenerar token del bot de telegram, todavía son pruebas
> internas mías, pero debo hacerlo cuando lance pruebas públicas.

### Qué hacer

- El token completo quedó expuesto en una conversación con la IA
  (se pegó en un comando `curl` de `getMe` el 2026-12-26). Tratarlo como
  comprometido.
- Regenerarlo **antes de lanzar pruebas públicas** (momento elegido por el
  usuario; no antes, porque sigue siendo entorno de pruebas interno):

  1. Abrir **@BotFather** → `/mybots` → bot "APD Informes"
     (`@apd_informes_bot`) → **API Token** → **Revoke current token**.
  2. Copiar el token nuevo.
  3. Reemplazarlo en `.env` (`TELEGRAM_BOT_TOKEN`) en todos los entornos
     donde se use (local y VPS si corresponde).

### Impacto del cambio

- El token viejo deja de funcionar de inmediato tras el revoke; las corridas
  programadas que lo usen fallarán hasta actualizar `.env`.
- Coordinar con el lanzamiento: si se regenera justo antes de invitar
  docentes, no hay mensajes perdidos que reconstruir.

### Tareas relacionadas (opcional, mismo release)

- Actualizar instrucciones de alta de docentes con el nombre visible nuevo
  del bot ("APD Ofertas", `first_name` cambiado vía `/setname`) manteniendo
  el username `@apd_informes_bot`.
