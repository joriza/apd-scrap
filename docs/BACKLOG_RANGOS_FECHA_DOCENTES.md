# Backlog: Rangos de fecha para docentes (inclusión/exclusión)

> Disposición del usuario (2026-12-27): al backlog. Por ahora es elección
> manual según las pruebas.

## Petición original (2026-12-27)

> Para los docentes, rango de fecha, y que sea de inclusión o exclusión.
> Por ejemplo Rango: incluir 10-02-27 a 15-12-27 o Excluir 16-12-27 a 09-02-28.
> Ambos son rangos que significan lo mismo, uno por inclusión y otro por
> exclusión. Son solo ejemplo de formato, acomode el formato de carga de dato
> como sea más conveniente.
>
> Contemple también: como el ritmo es cíclico todos los años podría ser rango
> sin año, para que funcione de igual manera para todos los años siguientes.

## Problema

El perfil de docente (`docentes/*.yaml`) es estático: materias y escuelas
aplican igual todo el año. Falta expresar ventanas de vigencia, por ejemplo
un docente que en vacaciones (16-12 a 09-02) no quiere que se le ofrezca
nada, o que solo quiere ofertas dentro del ciclo lectivo.

## Diseño propuesto

Nuevo campo `rangos` en el YAML del docente, con dos modos equivalentes
(un rango de inclusión y su complemento de exclusión expresan lo mismo;
la UI/forma elegida es libre, la semántica es la de ventana activa):

```yaml
# Ventana anual CON año (específica de un ciclo lectivo):
rangos:
  - modo: incluir           # solo se informa dentro de la ventana
    desde: "2027-02-10"
    hasta: "2027-12-15"

  - modo: excluir           # no se informa dentro de la ventana
    desde: "2027-12-16"
    hasta: "2028-02-09"

# Ventana recurrente SIN año: se aplica todos los años.
# formato MM-DD
rangos:
  - modo: excluir
    desde: "12-16"
    hasta: "02-09"          # cruza fin de año: desde > hasta = envuelve
```

Reglas:

1. **Sin año** (`MM-DD`): recurrente, aplica todos los años. Con año
   (`YYYY-MM-DD`): aplica solo a ese ciclo lectivo. Un rango con año puede
   convivir con uno sin año (el específico gana durante su vigencia).
2. **Rango que envuelve el fin de año** (`desde > hasta`, ej. 12-16 → 02-09):
   válido y esperado; cubre dic→feb.
3. Si existen varios rangos `incluir`, la vigencia es la unión de las
   ventanas. Los `excluir` restan de esa unión (o de "todo el año" si no hay
   incluir). Precedencia: excluir gana sobre incluir en solape.
4. `rangos` vacío o ausente = comportamiento actual (todo el año).
5. La comparación usa la fecha de inicio de la oferta (campo relevante del
   embudo, a confirmar en implementación: `iniciooferta` o `tomaposesion`).

## Alcance de implementación

- `apd_scrap/docentes.py`: parseo + validación (formato de fecha, modo
  válido, no solapado ambiguo) del campo `rangos` en el loader v2.
- Filtro de vigencia donde hoy se aplica `materias`/`escuelas_excluidas`
  (embudo/informe): una oferta fuera de vigencia se trata como no elegible
  para ese docente (ni informe ni escalafón).
- Informes/Telegram: indicar cuando un docente está fuera de ventana
  (ej. en `--informar-config`), para que sea visible en soporte.
- Tests: envolvente fin de año, con/sin año, combinación incluir+excluir,
  ausencia del campo (regresión), límites inclusive/exclusive de `desde`/
  `hasta` (decidir: incluir ambos extremos).

## Relacionados

- `odd/tasks/multi-docente-fase2.md` (loader v2, Etapa 3)
- `docs/BACKLOG_EXCLUSION_ESCUELAS.md` (estado ternario de escuelas)
- Pendiente de la sesión: `chat_id` de Patricia Soliz y Yanina Duran
  (docentes 3 y 4, dados de alta 2026-12-27 con todo incluido por defecto;
  pasarán exclusiones luego — este rango de fechas es la herramienta natural
  para eso).
