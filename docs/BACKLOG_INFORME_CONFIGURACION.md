# Backlog: informe de configuración al docente (a pedido del usuario, 2026-12-26)

> Estado (2026-12-27): **implementado** solo por comando — `/config`
> (listener long polling con `--escuchar`, cada docente que recibe informes
> ejecuta el comando) y `--informar-config` manual. Sin envío periódico
> automático. Ver `docs/IMPLEMENTACION_INFORME_CONFIG.md`.

> Agregar al backlog: que periódicamente se informe a cada docente la
> configuración de la aplicación — datos de oblea, exclusiones, horarios
> ocupados y demás cuestiones que afectan al informe. Hasta que se defina la
> periodicidad, será un envío a pedido manual del usuario.

## Regla de negocio

- Cada docente debe poder verificar qué datos tiene cargados el sistema sobre
  él, porque son los que deciden qué ofertas le llegan:
  - **Datos de oblea**: nombre, distritos (los 3 solicitados), asignaturas
    autorizadas (techo, fuente: portal PID, año vigente).
  - **Exclusiones**: materias excluidas (si `materias_modo: excluir`) y
    escuelas excluidas (cuando se implemente `escuelas_excluidas`,
    docs/BACKLOG_EXCLUSION_ESCUELAS.md).
  - **Horarios ocupados**: bloques por día/escuela/materia que causan
    incompatibilidad horaria.
  - **Otros parámetros que afectan el informe**: prioridad, `materias_modo`,
    traslado mínimo (`GAP_MIN`) y cualquier regla futura del embudo.
- **Periodicidad**: sin definir. Hasta entonces, envío manual a pedido del
  usuario (comando explícito; nunca automático en las corridas regulares).

## Diseño propuesto

1. **Comando CLI**: `main.py --informar-config [DIR_DOCENTES]` (o por docente:
   `--informar-config --docente 2`). Solo envía; no genera PDF (mensaje de
   Telegram formateado; si crece mucho, evaluar PDF chico).
2. **Contenido por docente** (fuente: su YAML + oblea cacheada si existe):
   ```
   Tu configuración en el sistema (generada: <fecha>)
   • Distritos: MERLO, MORENO, ITUZAINGO
   • Asignaturas autorizadas (oblea 2027): 109
   • Materias excluidas: —
   • Escuelas excluidas: —
   • Horarios ocupados:
       lunes 13:00-17:10 esc. 0073MT0002 (IAE)
       ...
   • Otras reglas: traslado mínimo 30 min, ofertas ≥ 12 hs de publicadas
   ¿Algo incorrecto? Los datos de oblea se reclaman en la plataforma;
   exclusiones y horarios se ajustan con tu referente.
   ```
3. **Privacidad**: el CUIL y el chat_id NO se informan (el docente ya sabe
   dónde está; el CUIL no se expone). Máscara si algún día hace falta.
4. **Envío**: vía `Notificador` existente (chat_id del docente). Docentes sin
   chat_id (alta pendiente) se omiten con warning, igual que los informes.
5. **Docente id 1 (Jorge)**: caso especial de pruebas — el comando debe
   permitir elegir el docente destino para no enviarle nada por accidente.
6. **Tests**: contenido del mensaje por docente (campos presentes), docente
   sin chat_id omitido, formato de horarios ocupados v2, docente en modo
   excluir vs incluir.

## Relacionado

- Reglas vigentes registradas en memoria:
  - Oblea = fuente de verdad de materias/distritos (`oblea-fuente-verdad-materias`).
  - Año de listado manual, vigente 2027 (`oblea-anio-listado-manual`).
  - Alta default de docentes desde oblea; id 1 caso especial.
- Futuras features que alimentan este informe: `fetch_oblea`,
  `escuelas_excluidas` (backlog de exclusión de escuelas).

## Variante 2: comando del bot `/config` (consulta del usuario, 2026-12-26)

Segunda vía de pedido: cada docente solicita su informe cuando lo requiere con
un comando al bot (ej. `/config`); complementa el envío manual con
`--informar-config` (ambas vías comparten el mismo generador de mensaje).

### Mecanismo elegido: long polling

- **Decisión (usuario, 2026-12-26)**: long polling con `getUpdates` en bucle.
- **Motivo**: el proveedor de internet del usuario usa CGNAT — sin IP pública,
  un webhook sería imposible sin túnel (Cloudflare Tunnel/ngrok) o VPS. El
  polling solo abre conexiones SALIENTES: inmune a CGNAT, NAT doméstico e IP
  dinámica.
- Si el listener migra a un VPS con IP pública (BACKLOG_VPS_GRATUITO), puede
  reevaluarse webhook, sin urgencia.

### Cuestiones a tener en cuenta

1. **Whitelist por chat_id**: solo se atiende a chat_ids presentes en los YAML
   de `docentes/`; chat desconocido → ignorar (y loguear, ver punto 5). Cada
   docente solo puede obtener SU configuración; sin filtración cruzada.
2. **Comandos**: `/config` primero; extensible (`/estado`, `/ayuda`).
   Mensajes que no son comandos se ignoran (no responder a texto libre).
3. **Un único consumidor de `getUpdates`**: mientras el listener corre, ningún
   otro proceso (script local, curl manual) debe llamar `getUpdates` — Telegram
   reparte los updates entre consumidores y el listener podría "robarse" un
   mensaje (ej. el `/start` de un alta nueva).
4. **Proceso residente**: requiere un proceso continuo (VPS ideal; la PC del
   usuario mientras esté encendida sirve para la fase actual). No encaja en
   GitHub Actions (corridas finitas).
5. **Alta de docentes nuevos con el listener corriendo**: loguear todo mensaje
   de chat desconocido con su chat_id y nombre — el alta se puede hacer desde
   el log sin detener el listener; alternativa manual: pausar el listener un
   minuto y capturar con `getUpdates` a mano.
6. **Privacidad**: responder solo al chat que preguntó; nunca reenviar datos
   de otro docente; el informe no incluye CUIL ni chat_id (misma regla del
   informe de configuración).
7. **Robustez del bucle**: capturar excepciones por ciclo (fallo de red no
   corta el listener), backoff ante errores persistentes, y log claro de
   arranque/parada. Limitar a comandos válidos para evitar gasto en spam.
8. **Tests**: parser de comandos, whitelist válida/inválida, respuesta
   generada por comando, comportamiento ante mensaje no-comando.

### Relación con el informe de configuración

- El generador de contenido es ÚNICO (misma función para `--informar-config`
  y `/config`); cambia solo el disparador (CLI manual vs mensaje del
  docente). Implementar primero el generador + CLI; el listener es un wrapper
  posterior y opcional.
