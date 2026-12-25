# Análisis: variante "escuela informada siempre en caídas" vs. exclusión actual

Fecha: 2026-12-27. Sobre la feature recién implementada
(`escuelas_excluidas`, `odd/tasks/escuelas-excluidas.md`). Análisis solo:
nada de esto está implementado ni comprometido.

## Lo que ya existe hoy (línea de base)

Con `escuelas_excluidas`, una oferta de escuela excluida:

1. SÍ entra al embudo (pasa el prefiltro de materias → `cand`).
2. Sale antes del bloqueo por solape (no compite).
3. Aparece en la tabla **CAÍDAS del PDF** con la fila completa
   (S.Rev., ige, Materia, **Escuela**, **Domicilio**, Horario) y Motivo
   "Escuela excluida" (reporte.py ya muestra domicilio por fila).
4. Se agrega al resumen de motivos por cantidad al pie del PDF.

O sea: la mitad de la variante pedida ya existe — la escuela excluida
**ya se informa siempre en caídas**. Lo que falta del pedido es la
**justificación pertinente** (hoy el motivo es genérico, no dice POR QUÉ).

## Variante A (mínima): exclusión con justificación por escuela

El YAML pasa de lista a admitir motivo por escuela (opcional, retrocompat):

```yaml
# Forma actual (sigue válida): solo restringe, motivo genérico.
escuelas_excluidas: [MS0002, MS0015, DM0457]

# Nueva (opcional): código -> justificación que sale en el Motivo.
escuelas_excluidas:
  MS0002: "incompatibilidad personal (mismo domicilio que otra)"
  MS0015: "lejos de mi residencia habitual"
  0073MT0005: "malas referencias"
```

- El motivo informado pasa a ser "Escuela excluida — lejos de mi
  residencia habitual" (se recorta a ancho de columna del PDF).
- **Costo**: bajo. Loader (~15 líneas + validación), `motivo_de` toma el
  motivo por ige (mapa pasado por `evaluar` → o mejor: `causas` ya viaja
  al reporte; agregar `motivos_escuela: {codigo: texto}` junto a
  `causas` en la firma de `evaluar` o resolver en el pipeline antes de
  `generar_pdf`), reporte.py usa ese texto si existe. Tests: ~8-10.
  Estimado: **60-90 líneas**. Sin cambios de contratos: `elegidos` y
  `causas` quedan igual; el estado del sistema sigue binario
  (elegible/caída).
- **Riesgo**: ninguno relevante. Default sin motivos = idéntico a hoy.

## Variante B (tercer estado): escuela "observada" que NO excluye

La escuela marcada **no saca la oferta del embudo**: compite, puede ser
ELEGIBLE, y además se informa siempre — si queda elegible, con una marca;
si cae por otra causa, con ambas justificaciones. El informe pasa de
binario (elegible/caída) a ternario (elegible / elegible-observada /
caída).

**Costo** (por sección):

| Touch point | Cambio | Costo |
|---|---|---|
| YAML + loader | campo nuevo `escuelas_observadas` (o modo `marcar` junto a `escuelas_excluidas`) con motivo | ~25 líneas + tests |
| `evaluar` | no corta; la marca debe **viajar en `elegidos`**, que hoy es la tupla `(ige, escuela, franjas)` — contrato consumido por enriquecimiento, reporte y pipeline | firma nueva de `elegidos` (4-tuple o dict) → refactor de TODOS los consumidores; ~60-100 líneas + ajuste de tests existentes |
| `motivo_de` | nueva capa de precedencia | menor |
| reporte.py PDF | columna/marca nueva en la tabla de ELEGIBLES ("Obs.: lejos de mi residencia") + recuento | ~40-60 líneas |
| Caption Telegram (`notif.reporte`) | conteo con observadas separado o conjunto | ~15 líneas |
| `config_informe` | informar escuelas observadas | menor |
| Tests | nuevos + retrocompatibilidad de la tupla | ~15-20 |

Estimado total: **200-300 líneas**, un commit-slice propio, con el riesgo
principal en el contrato de `elegidos` (código que comportamiento no
pedido también consume → verificación diferencial obligatoria del informe
PDF y del caption).

**Valor**: solo se justifica si el objetivo real es "no perder la oferta":
que la escuela marcada SIGA pudiendo ser elegible y el docente decida a
la vista. Si el objetivo es solo trazabilidad (ver por qué no llega
nada de esa escuela), la variante A lo cubre completo con un cuarto del
costo.

## Recomendación

1. **Ahora: variante A** — justificación por escuela en el motivo de
   caída. Baja, sin estados nuevos, cierra el pedido ("informada siempre
   en caídas y con la justificación pertinente"): ya se informa siempre;
   con A, la justificación es la tuya, palabra por palabra.
2. **Variante B**: dejarla en backlog para cuando haya un caso de uso
   real (p. ej., una escuela que querés mirar de a poco). No agregar el
   tercer estado por anticipación: rompe el binario elegible/caída que
   hoy sostiene informe, caption y enriquecimiento, y el costo no se
   recupera sin uso.

## Relacionado

- `odd/tasks/escuelas-excluidas.md` (feature base, implementada).
- `docs/BACKLOG_EXCLUSION_ESCUELAS.md` (invariante: solo restringe).
- Si se hace A, el informe de configuración (`config_informe`) puede
  mostrar los motivos por escuela — mismo dato, un solo generador.
