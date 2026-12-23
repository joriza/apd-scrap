# Implementación: modo multi-docente (docentes/*.yaml)

Opción A de docs/ANALISIS_MULTIDOCENTE.md, implementada en la feature
`feat/multi-docente` (ODD: odd/tasks/multi-docente.md).

## Esquema de docentes/*.yaml

```yaml
# docentes/izaguirre.yaml
nombre: "Jorge Izaguirre"
chat_id: 942975546
distritos: ["MERLO"]        # 1 a 3; unidad de búsqueda única del docente
materias: []                # vacío = todas; códigos de incumbencia
activo: true                # default true

# Campos reservados para fases futuras (se aceptan, aún sin efecto):
horarios_ocupados: {}       # {"lunes": ["08:00-12:00"], ...}
domicilio: {}               # {"lat": ..., "lng": ...} para matriz de traslados
puntajes: {}                # por ciclo lectivo: {"2026": {"vigente_desde": "...", "materias": {"*RA": 78.5}}}
```

Reglas de validación (`apd_scrap/docentes.py`):
- `nombre`, `chat_id` (numérico) y `distritos` (1 a 3) son obligatorios.
- Distritos se normalizan a mayúsculas.
- Un YAML inválido levanta `ValueError` al arrancar (config rota = fallar temprano).
- `activo: false` excluye al docente de la corrida.
- Sin directorio o sin YAMLs → lista vacía (modo single-docente heredado intacto).

## Flujo (run_lectura_docentes)

1. **Unión de distritos**: se consulta la API UNA vez por cada distrito de
   la unión de los docentes activos (ingesta desacoplada de los docentes).
2. **Embudo por docente**: `evaluar()` corre sobre el conjunto de docs de
   los distritos de ese docente (una sola unidad de búsqueda).
3. **Informe por docente**: un solo PDF por docente que agrega sus
   distritos (etiqueta `MERLO+MORON`), con slug del nombre en el archivo.
4. **Envío por docente**: cada docente recibe su informe en SU chat_id;
   caption con `[nombre]`. Fallo suave: un docente con envío o embudo
   fallido no corta a los demás; exit 0 solo si a todos les fue bien.
5. **Latidos**: docente cuyos distritos no trajeron ofertas recibe el
   mensaje "sin ofertas"; API caída tras reintentos avisa a cada docente.

## Uso

```bash
python main.py --lectura --enviar --docentes          # docentes/*.yaml
python main.py --lectura --enviar --docentes mis_dir  # directorio propio
python main.py --lectura -d merlo                     # modo anterior, sin cambios
```

Requisitos: `TELEGRAM_BOT_TOKEN` en .env (bot único); cada docente debe
haberle escrito al bot primero para habilitar el chat.

## Retrocompatibilidad

Sin `--docentes`, todo el comportamiento previo es idéntico (verificado
diferencialmente contra origin/main: ayuda, parseo y salida sin cambios;
la única diferencia es la opción nueva, aditiva).

## Futuro (no implementado)

- Filtro por `materias` del docente en el embudo.
- Filtro por `horarios_ocupados` (nueva causa `horario_ocupado`).
- Matriz de traslados (domicilio↔escuela, escuela↔escuela).
- Puntajes por materia con vigencia por ciclo + puesto real/simulado
  en el escalafón (requiere endpoint de puntajes, en investigación).
