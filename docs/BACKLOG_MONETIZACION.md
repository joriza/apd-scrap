# BORRADOR (no vinculante): monetización y capa gratuita

> Último paso por realizar. Documentado a pedido del usuario (2026-12-26):
> el proyecto toma forma de servicio para otros docentes ("clientes") y hay
> que pensar monetización con una capa gratuita. BORRADOR DE DISCUSIÓN:
> ninguna opción está decidida ni comprometida.

## Contexto que condiciona

- El servicio ya separa "sistema" de "cliente": un docente = un YAML con
  chat_id, oblea, exclusiones, horarios (docs/ALTA_DOCENTE_TELEGRAM.md).
- Ingesta propia (3 endpoints públicos de ABC), envío por Telegram, VPS
  planeado (BACKLOG_VPS_GRATUITO). Costo marginal por cliente bajo.
- Datos personales en el YAML (CUIL, horarios, domicilio): Ley 25.326 de
  protección de datos — tratar en cualquier modelo pago (términos, borrado,
  privacidad ya presente en el código: CUIL excluido de logs).
- La información de origen (ofertas de ABC) es pública y gratuita: se cobra
  el SERVICIO (selección personalizada + notificación oportuna), no el dato.

## Opciones de modelo (borrador)

### Opción A — Freemium por profundidad (recomendada para empezar)

- **Gratuita**: 1 distrito, informe diario (o en cada corrida regular),
  materias de la oblea sin exclusiones, sin informe de configuración.
- **Pago** (suscripción mensual baja, ej. arancel fijo): todos los distritos
  de la oblea, exclusiones de materias y escuelas, horarios ocupados,
  informes simulados, `/configuracion` por bot, prioridad de envío.
- **Pros**: la capa gratuita ya es útil y demuestra valor; la conversión
  natural es quien necesita más de 1 distrito o exclusiones.
- **Contras**: requiere controlar límites por cliente (feature flag en el
  YAML o tabla de plan).

### Opción B — Freemium por frescura

- **Gratuita**: informe con retraso (ej. se envía con la corrida de la noche).
- **Pago**: notificación casi inmediata tras cada corrida/incremental.
- **Pros**: simple de explicar ("quién avisa primero, gana el cargo").
- **Contras**: el valor real depende de la cadencia de la API; riesgo de que
  la gratuita sea demasiado buena (después de 12 hs la oferta ya no es
  elegible por la regla S10 — ojo: la regla de 12 hs podría hacer la capa
  gratuita poco atractiva por diseño).

### Opción C — Pago único por ciclo lectivo

- Arancel una vez por ciclo (ej. por el listado anual). Sin suscripción.
- **Pros**: alineado al ciclo de inscripción (oblea por año); menos fricción.
- **Contras**: sin ingreso recurrente; el soporte dura todo el ciclo igual.

### Opción D — Modelo híbrido con referidos

- Base A o C + mes(es) gratis por docente referido que se dé de alta.
- **Pros**: el canal de captación más barato es la propia red de docentes.
- **Contras**: requiere identidades/invitaciones; más implementación.

### Opción E — No monetizar de momento (validación) — DETALLE

Operar con 5–10 clientes reales de prueba, medir uso y qué piden, y recién
entonces fijar el modelo. La capa gratuita es TODO el alcance actual.

**Objetivo**: tomar la decisión de monetización con evidencia de uso real, no
con supuestos. La pregunta que responde E no es "¿pagarían?" sino "¿qué
del servicio usan, cuándo y cuánto lo valoran?".

**Ventana estacional (dato del usuario 2026-12-26, CONFIRMADO CON NÚMEROS de
la BD — ofertas por mes de `iniciooferta`, MERLO, ciclos 2025-2026):** pico
absoluto en **marzo** (3.007 / 2.658 ofertas, ~10x enero); abril-alto
(1.120 / 1.660); meseta mayo-junio; valle julio (~400); **segundo pico
agosto-septiembre** (1.674/1.479 y 1.370/1.289 — hallazgo de la BD, no
mencionado por el usuario); declive octubre-noviembre; diciembre bajo
(338/239); **enero piso absoluto** (64/81, ~3% del pico); mediados de febrero
despierta (315-353). Implicancias: (1) la validación debe estar operando
ANTES de mediados de febrero para capturar el pico marzo-abril completo;
(2) agosto es un segundo momento de captación de clientes; (3) infraestructura
(VPS, corridas) se dimensiona para ~10x la carga de enero; (4) la mejor
ventana de medición es feb(mitad)–junio; diciembre–enero solo sirven para
preparar infra y probar con simulados.

**Instrumentación mínima (pre-requisito de E, todo medible con lo existente):**

1. **Por cliente y por corrida**: ofertas publicadas del distrito, ofertas
   que le autorizó el filtro, elegibles, caídas y motivos, informes enviados
   OK/fallo. (Ya se loguea; agregar tabla de uso o resumen en la BD.)
2. **Interacción del docente**: mensajes recibidos del docente (con listener:
   /configuracion, /estado, consultas por texto), respuestas/reclamos,
   reportes de error de datos de oblea.
3. **Ciclo de vida**: fecha de alta, distritos solicitados vs usados, cambios
   de horarios/exclusiones pedidos por el cliente (son proxy directo de
   "necesito más personalización = disposición a pagar la capa paga").
4. **Fracción de valor**: cuántas de las ofertas elegibles que le llegaron al
   docente las tomó de verdad (se puede preguntar en encuesta mensual; el
   ganador de cada oferta ya está en la BD — cruces posibles).

**Qué observar / hipótesis a validar (checklist de la validación):**

| Hipótesis | Señal que la confirma |
|---|---|
| El informe diario alcanza (o se pierden cargos por demora) | % de ofertas elegibles que seguían vigentes al leerse vs tomadas por otro |
| La personalización (exclusiones, horarios) es lo valioso | # de clientes que piden exclusiones/horarios sin que se los ofrezcan |
| Multi-distrito es el motor de pago | % de obleas con >1 distrito solicitado en la muestra |
| El canal Telegram es suficiente | quejas de canal / pedidos de otro medio (email, app) |
| El precio psicológico | respuesta directa al preguntar "¿cuánto pagarías por esto al mes?" en encuesta de salida |

**Plan operativo sugerido de E:**

1. **Ene 2027** (temporada baja): instrumentar métricas (punto 1-2), afinar
   el alta con 1-2 docentes de confianza, probar todo con simulados.
2. **1ª quincena de feb 2027**: captar 5–10 clientes reales (boca a boca,
   gratis y sin compromiso declarado), dejarlos operando ANTES del pico.
3. **Mar–abr 2027 (pico)**: NO intervenir más que para soporte; medir todo;
   registrar cada pedido de "¿esto se puede personalizar?" — es oro para el
   diseño de la capa paga.
4. **May 2027**: encuesta corta de salida (3 preguntas) + análisis de
   métricas + decisión: modelo (A–D), precio y alcance de la gratuita.

**Mitigación "acostumbra a todo gratis" — texto del aviso de alta (definido,
copiado al mensaje de bienvenida cuando se implemente):**

> "Bienvenido/a al sistema de informes de ofertas APD. El servicio es
> gratuito durante esta etapa de prueba; en el futuro se evaluará un
> arancel. Si te quedás, es porque el servicio te resulta útil."

Se entrega en el mensaje de bienvenida del alta (variante A o B), una sola
vez; no se repite en cada informe.

**Métricas de éxito de la validación** (mínimo para decidir): ≥5 clientes
activos durante el pico completo; ≥4 semanas de datos de uso; respuesta a la
encuesta de al menos la mitad; y una lista escrita de pedidos de
personalización con frecuencia de cada uno.

**Pros**: cero trabajo de facturación ahora; datos reales para decidir; el
pico marzo-abril valida el producto justo cuando más valor tiene.
**Contras**: pospone el ingreso; riesgo de acostumbrar a "todo gratis" (mitigar
avisando desde el alta que el servicio evaluará arancel a futuro); requiere
disciplina de medición (el punto 1 no es opcional: sin métricas, E se degrada
a "probar y opinar").

## Alcance sugerido de la capa gratuita (borrador mínimo viable)

1. Un distrito (el de residencia de la oblea).
2. Informe con la corrida regular diaria (misma para todos).
3. Materias: todas las de la oblea (sin exclusiones).
4. Sin horarios ocupados personalizados.
5. Alta autoservicio por Telegram (variante B del alta).
6. Soporte: autoayuda + canal del usuario, sin SLA.

Todo lo demás = capa paga, cuando exista.

## Prerrequisitos técnicos/administrativos (independientes del modelo)

1. Multi-tenant real: plan por docente en el YAML o tabla aparte (no hardcode).
2. Límites enforceables en el embudo (distritos/materias según plan).
3. Medios de cobro (MercadoPago es el estándar en Argentina; link de pago o
   suscripción), facturación/monotributo según lo que aconseje el contador.
4. Términos de servicio y política de datos (CUIL/horarios/domicilio), baja
   del cliente con borrado de su YAML y datos.
5. Control de abuso: límite de reintentos, chat_id verificado, un plan por
   persona (documento de oblea como identidad).
6. Observabilidad de uso por cliente (cuántos informes, clics de lectura).

## Decisión pendiente del usuario

- Elegir modelo (A–E), fijar precio/arancel y alcance final de la gratuita.
- Nada de esto se implementa hasta decisión explícita.
