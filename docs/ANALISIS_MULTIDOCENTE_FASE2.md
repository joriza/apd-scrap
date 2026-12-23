# Análisis: multi-docente Fase 2 (escalado, datos y configuración)

Análisis solicitado por el usuario 2026-12-23. NO implementa nada: fija
posiciones de diseño y marca las decisiones pendientes de confirmación
(**DECISIÓN**). Es complemento de docs/ANALISIS_MULTIDOCENTE.md (Fase 1).

## 1. Clave primaria de docente: CUIL vs ID

Candidatas:

| Opción | Pros | Contras |
|---|---|---|
| **A. CUIL como PK** | Dato único por persona, natural, ya maneja el dominio escolar | Es dato personal sensible: ahora mismo `docentes/*.yaml` es versionable; meter CUIL ahí (o peor, en logs/informes) amplifica exposición |
| **B. ID interno corto (recomendado)** | Estable, no revela datos personales, sirve para ordenar, es la clave de todo (YAML ↔ informe ↔ log) | Un dato más que mantener (pero el nombre del archivo YA es un ID de facto) |
| **C. Ambas (ID como PK, CUIL como atributo opcional)** | Lo mejor de las dos: el CUIL solo se usa cuando hace falta (escalafón real, p. ej.) y vive opcional en el YAML | — |

**Recomendación: C.** ID corto derivado del nombre del archivo
(`izaguirre.yaml` → `id: izaguirre`, validado slug), con `cuil` como
campo opcional. El `id` resuelve la prioridad de armado de informes PDF:
orden de reporte = campo nuevo `prioridad` (int, opcional, default =
orden alfabético del id). El CUIL solo se agrega cuando se implemente el
puesto real en el escalafón, y queda excluido de logs.

**Privacidad:** la información es pública entre docentes, no al público
general. Implicancia operativa: el repo NO debe publicarse con datos de
docentes reales si se hace público (decisión "No publicar por ahora"
cubierta); el PDF/Telegram ya está acotado a los chats de los docentes.
**DECISIÓN** — confirmar C y el campo `prioridad`.

## 2. Geolocalización: posición general para escuelas sin coords

Estado: 82 escuelas con coords (seed ActosPublicos, DM/MS); el resto de
los partidos sin geolocalizar. Geolocalizar es manual y progresivo.

**Posición general (recomendada, ya implementada así):**

1. **Merlo (distrito de BD y detalle): geolocalización obligatoria en el
   mediano plazo** — el informe de Merlo con traslados estimados es el
   producto central. El JSON de coords se completa gradualmente; mientras
   falte una escuela de Merlo, esa pareja de escuelas usa el proxy.
2. **Escuelas sin coords (cualquier distrito): proxy de hueco de reloj**
   — hueco < 30 min entre escuelas distintas → caída
   `CAUSA_TRASLADO_MENOR_30` (comportamiento conservador actual). Es la
   posición ya implementada en T3: **coherente, no requiere acción**.
3. **Causa visible**: cuando el informe caiga por proxy, el motivo
   "Traslado < 30 min" ya distingue del estimado "Traslado insuficiente";
   el usuario puede saber qué pares aún dependen de coords.

**Mantenimiento:** el JSON `escuelas_coords.json` se completa a mano
(campo `fuente` ya existe para auditar el origen de cada coord).
**DECISIÓN** — confirmar esta posición como política oficial.

## 3. Lectura de la API: estrategia de ingesta multi-distrito

Flujo correcto (y ya implementado): **unión de distritos de los docentes
activos → una lectura por distrito → embudo por docente sin re-lecturas**.

El riesgo real con 9 distritos (3 docentes × 3) es la **ráfaga inicial**:
9 lecturas consecutivas contra la misma API. Evaluación de alternativas:

| Estrategia | Riesgo de baneo | Latencia del informe | Complejidad |
|---|---|---|---|
| A. Leer TODO al inicio (actual) | Máximo: 9 pedidos seguidos | Mínima | Ya implementada |
| B. Leer bajo demanda por docente | Re-léen distritos compartidos (violación de S3) | Media | Alta (invalida la unión) |
| **C. Unión ordenada con pausa intercalada (recomendada)** | Bajo: 1 pedido por distrito, separados por el rate limiter existente + espera configurable | Baja-media (pocos segundos extra) | Mínima: solo ajustar el rate limiter al loop de unión |

**Recomendación: C.** La unión ya garantiza 1 lectura por distrito;
agregar una espera configurable entre distritos (reutilizar el rate
limiter de `fetch_postulantes`) amortigua la ráfaga sin el costo de B.
Los reintentos de corrida completa ya cubren el caso "API caída".

### Temporal de ofertas publicadas (evaluación)

**Recomendación: mantener el temporal EN MEMORIA dentro de la corrida**
(diseño actual) y NO escribir un temporal a disco:

- `docs_por_distrito` ya vive solo durante la corrida (stateless por
  diseño del modo lectura); persistirlo a disco agrega borrado, corrupción
  por corrida interrumpida y un segundo lugar de verdad frente a la BD.
- El único caso que justificaría disco es reanudar la corrida tras una
  lectura exitosa de la API caída a mitad de informe — cubierto por los
  reintentos de corrida completa (se repite todo, con la API viva).
- Si en el futuro la ráfaga se vuelve lenta (9+ distritos), el paso
  natural es un cache temporal en disco con TTL de minutos, no un
  temporal estructural.

## 4. Persistencia BD: alcance por distrito

Situación: detalle e historial solo Merlo; 125 distritos en la provincia,
no se llegarán a todos.

**Posición recomendada:** la persistencia completa queda **seleccionable
por distrito** (lista explícita en config; hoy `["MERLO"]`). Los
distritos de los docentes NO incluidos en esa lista se tratan como
lectura efímera (solo informes, sin BD). Esto mantiene la BD chica,
backups rápidos y el esquema de estados/postulantes enfocado donde hay
historial real.

**DECISIÓN** — confirmar `persistencia_distritos: ["MERLO"]` en config.

## 5. Distritos y materias configurables (qué tomar y qué no)

Datos del usuario:
- Los distritos los elige cada docente **una vez al año**, **máximo 3**.
- Puede elegir menos de los posibles: tiene Merlo, Ituzaingó y Moreno,
  pero elige buscar **solo en Merlo**.

**Diseño recomendado:** el distrito declarado (interés) y el distrito
consultado (ingesta activa) se separan:

```yaml
# docentes/izaguirre.yaml — distritos: lista de objetos
distritos:
  - codigo: MERLO
    activo: true        # se ingesta y se informa
  - codigo: ITUZAINGO
    activo: false       # declarado, hoy sin búsqueda
  - codigo: MORENO
    activo: false
```

- Regla de vigencia: el usuario actualiza la lista una vez al año (misma
  cadencia que los puntajes, registro ya existente en Fase 1).
- El validador acepta también el formato actual `distritos: ["MERLO"]`
  (string = activo true) para no romper nada.
- La **unión de ingesta** cuenta solo los distritos activos de docentes
  activos; los inactivos quedan declarados para cuando se activen.
- **Materias**: el campo `materias` del docente ya existe (vacío = todas);
  el filtro duro del embudo (`ASIGNATURAS_AUTORIZADAS`) actúa como piso
  global. Falta conectar el filtro por materias del docente al embudo
  (tarea de Fase 2, pequeña: filtrar `cand` por incumbencia del docente).

**DECISIÓN** — confirmar el formato de `distritos` con `activo` por
distrito y la conexión del filtro de `materias` al embudo.

## 6. Código de escuela completo (multi-distrito)

Dato del usuario: al haber escuelas de varios distritos, hay que guardar
el **código completo** de escuela en todo caso donde se identifique una
escuela.

**Estado actual y posición:**

- La BD ya guarda el código completo (`ofertas.escuela` = `0136DM0453`):
  sin cambio.
- El embudo compara por clave de 6 letras (`DM0453`): es correcto porque
  el sufijo ES el código provincial de la escuela y el prefijo es el
  código del distrito-escuela de origen; dos entradas de la misma escuela
  en distritos distintos comparten sufijo. **Riesgo a validar con datos
  reales**: confirmar que no existen dos escuelas distintas cuyo código
  completo difiera solo en el prefijo con igual sufijo y sean escuelas
  realmente diferentes (validación barata sobre la BD una vez cargados
  más distritos).
- `escuelas_coords.json` sigue claveado por sufijo (provincial, único por
  escuela): correcto para multi-distrito.
- Los informes ya muestran el sufijo (`escuela[-6:]`): con multi-distrito
  conviene **agregar el distrito a la fila del informe** (la oferta ya
  trae `descdistrito`) para distinguir escuelas homónimas visualmente.
  **DECISIÓN** — agregar columna Distrito al PDF (pequeña, Fase 2).

## Resumen de decisiones a confirmar

1. PK de docente: **ID interno** (slug del archivo) + `prioridad` opcional
   para el orden de informes; `cuil` opcional, excluido de logs.
2. Política de geolocalización: Merlo obligatorio progresivo; resto y
   faltantes → proxy de hueco de 30 min (posición ya implementada).
3. Ingesta: unión con pausa intercalada entre distritos (rate limiter);
   temporal de ofertas **en memoria**, sin disco.
4. BD: persistencia completa por lista explícita `persistencia_distritos`.
5. Distritos por docente: lista de objetos `codigo` + `activo` (elegidos
   una vez al año, máx. 3); filtro de `materias` del docente al embudo.
6. Código de escuela completo en BD (ya cumple); validar unicidad del
   sufijo con datos reales; columna Distrito en el informe.
