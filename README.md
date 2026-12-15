# Monitor de Precios y Márgenes para Ferretería

> Pipeline de datos de punta a punta para detectar **erosión de márgenes**, **subas de costos no trasladadas** y **brechas de precio frente a la competencia** en una ferretería pyme. Costo de infraestructura cero: Python, DuckDB y GitHub.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![DuckDB](https://img.shields.io/badge/DuckDB-warehouse-yellow)
![Estado](https://img.shields.io/badge/estado-en%20desarrollo-orange)
![Datos](https://img.shields.io/badge/datos-100%25%20simulados-lightgrey)

---

## 1. Resumen ejecutivo

### El problema

Un dueño de ferretería no pierde plata por falta de dashboards. La pierde por tres cosas concretas:

1. **Subas de costos que no traslada al precio.** El proveedor aumenta, el dueño se entera tarde y el margen se erosiona sin que nadie lo note. En Argentina, con inflación y dólar en movimiento, esto es crítico.
2. **Precios mal posicionados frente al mercado.** Demasiado caro en productos que el cliente compara (se pierden ventas) o demasiado barato en productos donde sobraba margen.
3. **Productos críticos que nadie mira.** Alta rotación con margen bajo.

### La propuesta de valor

> *Cada lunes, un resumen con los 10 productos donde estás perdiendo plata o dejando plata arriba de la mesa, y qué precio sugerimos.*

### Por qué existe este repo

- **Como caso de portfolio:** muestra modelado de datos con lógica de negocio real, validaciones automáticas y un enfoque de testing para analítica (escenarios plantados con "verdad de referencia").
- **Como plantilla freelance:** la estructura (raw → staging → marts → reporte semanal) se puede replicar con los datos reales de un comercio, reemplazando los generadores por la carga de sus planillas.

> ⚠️ **Todos los datos son simulados.** Ningún comercio real fue expuesto. Ver [Limitaciones](#6-limitaciones-de-los-datos-simulados).

---

## 2. Arquitectura y flujo end-to-end

```text
┌──────────────────────────────── FASE 2: DATOS CRUDOS (implementada) ────────────────────────────────┐
│                                                                                                       │
│  config/parametros.yml ──────────────┐   (IVA, umbrales, margen mínimo por categoría)                │
│                                      ▼                                                                │
│  01_generar_productos.py ──► productos.csv                                                           │
│          │                                                                                            │
│          ▼                                                                                            │
│  02_generar_costos.py ─────► tipo_cambio.csv, costos_proveedor.csv, _escenarios_costos.csv           │
│          │                                                                                            │
│          ▼                                                                                            │
│  03_generar_precios_propios.py ─► precios_propios.csv, _escenarios_precios.csv                       │
│          │                                                                                            │
│          ▼                                                                                            │
│  04_generar_competencia_y_ventas.py ─► precios_competencia.csv, ventas.csv,                          │
│                                        _escenarios_competencia.csv                                    │
│                                                                                                       │
│  Cada script termina con validaciones `assert` (grano, integridad, rangos, escenarios)               │
└───────────────────────────────────────────────┬───────────────────────────────────────────────────────┘
                                                │  data/raw/*.csv  (la capa raw no se modifica nunca)
                                                ▼
┌──────────────────────────────── FASE 3: WAREHOUSE (próxima) ─────────────────────────────────────────┐
│  DuckDB (data/warehouse/*.duckdb)                                                                     │
│    raw ──► staging (SQL: precio neto = final / 1,21; costos USD → ARS; vigencias)                    │
│        ──► marts   (margen, brecha vs. mercado, alertas, impacto en $)                               │
└───────────────────────────────────────────────┬───────────────────────────────────────────────────────┘
                                                ▼
┌──────────────────────────────── FASE 4: SALIDA (pendiente) ──────────────────────────────────────────┐
│  Tablero (Power BI / Looker Studio)  +  Resumen semanal "Top 10 acciones"                            │
└───────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Principios de diseño**

- **Raw intocable:** los precios se guardan tal cual llegan (con IVA). La normalización (neto, conversión de moneda) vive en SQL, donde es auditable y reproducible.
- **Reproducibilidad:** semilla fija en todos los generadores. Quien clone el repo obtiene exactamente los mismos datos.
- **Config como código:** umbrales y márgenes por categoría están en `config/parametros.yml`, y los scripts validan contra ese archivo.

---

## 3. Modelo de datos y reglas de negocio

### 3.1 Tablas

| Tabla | Grano / clave | Contenido |
|---|---|---|
| `productos` | 1 fila por `sku` | Catálogo maestro: nombre, categoría (7 valores cerrados), marca, proveedor, unidad de venta, `activo`, `monitoreado_competencia`. |
| `costos_proveedor` | `(sku, fecha)` — *vigente desde* | Costo unitario neto y `moneda` (ARS/USD). Solo hay fila cuando el costo cambia. |
| `tipo_cambio` | 1 fila por `fecha` (lunes) | USD/ARS semanal simulado. |
| `precios_propios` | `(sku, fecha)` — *vigente desde* | Precio de venta final con IVA. Solo hay fila cuando el precio cambia. |
| `precios_competencia` | `(sku, fecha, competidor)` | Precio final del competidor y flag `disponible`. Solo SKUs monitoreados. |
| `ventas` | `(sku, fecha)` — semanal, `fecha` = lunes | Unidades e ingreso total con IVA. |

El detalle de columnas y tipos está en [`docs/diccionario_datos.md`](docs/diccionario_datos.md).

### 3.2 Reglas de negocio clave

**Precios e IVA**
- Todo se compara en **neto de IVA**. Los costos de proveedor vienen netos; los precios de venta y de competencia vienen con IVA (21%) y se normalizan en `staging`: `precio_neto = precio_final / 1,21`.

**Margen**
- Margen bruto **sobre precio de venta**: `margen = 1 − costo / precio_neto`.
- Precio sugerido para un margen objetivo: `costo / (1 − margen_objetivo)`. Los reportes mostrarán también el *markup* equivalente, porque el ferretero piensa en "le pongo X% al costo".
- **Margen mínimo por categoría** (no uno global), configurado en `config/parametros.yml`. Por ejemplo, tornillería 45% y herramientas eléctricas 18%.

**ARS vs. USD**
- Cada SKU tiene una moneda de costo **fija** durante todo el historial. Herramientas eléctricas ~80% en USD, sanitaria ~30%, el resto en ARS.
- Un costo en USD casi no cambia en dólares: **sube en pesos cuando se mueve el dólar**. Las alertas se evalúan siempre sobre el costo convertido a ARS.
- Los SKUs en USD se revisan con menos frecuencia, lo que produce más erosión en ese segmento.

**Comportamiento del dueño simulado**
- **Revisión por tandas:** cada categoría se revisa cada 2–4 semanas, con una fase propia.
- **Retraso:** en cada revisión, el dueño mira el costo de 1–3 semanas atrás.
- **Traslado parcial:** traslada entre 70% y 100% de la brecha entre su precio y el que daría su margen objetivo. Los precios solo suben.
- **Redondeo comercial:** el precio final se redondea a $10, $50 o $100 según el rango.
- **Margen inicial:** la mayoría arranca cerca del objetivo de su categoría; un 10% de los SKUs activos arranca por debajo del mínimo y casi no se revisa.

**Competencia**
- 3 competidores: MercadoLibre y dos ficticios (una ferretería industrial de avenida y un mayorista del conurbano sur).
- Relevamiento **quincenal** de los 40 SKUs monitoreados (carga semiautomática, no scraping masivo).
- La brecha se calcula contra la **mediana de competidores con stock**: `brecha = precio_propio / mediana_mercado − 1`. Un competidor sin stock no debe disparar una alerta.

**Ventas**
- Rotación muy desigual: el 25% de los SKUs concentra ~73% de las unidades.
- Estacionalidad suave, ruido de Poisson y descuentos de mostrador ocasionales (0–5%).
- Elasticidad moderada respecto del precio relativo al mercado, solo en los SKUs monitoreados.

### 3.3 Archivos auxiliares `_escenarios_*.csv`

Los archivos con prefijo `_` **no son tablas del modelo**. Son la **verdad de referencia** para testear las alertas de la Fase 3: casos plantados a propósito en los datos.

| Archivo | Casos plantados |
|---|---|
| `_escenarios_costos.csv` | 15 SKUs con suba de costo ≥ 5% (en pesos) en las últimas 3 semanas. |
| `_escenarios_precios.csv` | 35 SKUs: los 15 anteriores sin traslado al precio, más 20 con precio desactualizado desde el inicio. |
| `_escenarios_competencia.csv` | 18 SKUs: 8 más de 10% arriba del mercado, 6 más de 10% abajo y 4 "trampas" (competidor mucho más barato pero **sin stock**). |

Idea central: cuando exista la alerta, se mide **cuántos de esos casos detecta y cuántos falsos positivos genera**, como en un test de software.

---

## 4. Cómo ejecutar el proyecto localmente

**Requisitos:** Python 3.10 o superior (probado en 3.12) y Git.

```bash
# 1. Clonar
git clone https://github.com/maximoPasturensi/monitor-precios-ferreteria.git
cd monitor-precios-ferreteria

# 2. Crear y activar el entorno virtual
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt
```

**Ejecutar los generadores, en este orden** (cada uno depende de los anteriores):

```bash
python src/01_generar_productos.py
python src/02_generar_costos.py
python src/03_generar_precios_propios.py
python src/04_generar_competencia_y_ventas.py
```

Si todo está bien, cada script imprime `OK: ...` con la cantidad de filas generadas. Si alguna validación falla, el script se detiene con un mensaje `AssertionError` que indica qué regla se rompió.

**Estructura del repo**

```text
monitor-precios-ferreteria/
├── README.md
├── requirements.txt
├── config/
│   └── parametros.yml            # IVA, umbrales y margen mínimo por categoría
├── data/
│   ├── raw/                      # CSVs simulados (no se modifican)
│   └── warehouse/                # archivo .duckdb (no se versiona)
├── docs/
│   └── diccionario_datos.md
├── src/                          # generadores e ingesta
├── sql/                          # transformaciones (staging, marts)
└── reports/                      # salidas semanales
```

**Volumen de datos generado** (con la semilla por defecto)

| Tabla | Filas |
|---|---|
| `productos` | 200 (190 activos, 10 discontinuados) |
| `tipo_cambio` | 52 |
| `precios_competencia` | 3.120 |
| `ventas` | 10.400 |

---

## 5. Estado del proyecto y roadmap

- [x] **Fase 1 — Caso de uso y modelo de negocio mínimo:** nicho, cliente ideal, preguntas de negocio y umbrales.
- [x] **Fase 2 — Datos crudos:**
  - [x] Estructura del repo y diccionario de datos con granos definidos
  - [x] Generadores `01` a `04`, con semilla fija
  - [x] Validaciones `assert` en cada etapa
  - [x] Escenarios plantados como verdad de referencia
- [ ] **Fase 3 — Warehouse y lógica de negocio** *(próximo)*
  - [ ] Cargar los CSV en DuckDB (capa `raw`)
  - [ ] Capa `staging` en SQL: precio neto, costos convertidos a ARS, vigencias por fecha
  - [ ] Marts: margen bruto, variación de costo, brecha vs. mercado, impacto en $
  - [ ] Alertas: margen erosionado, brecha ±10%, Top 10 acciones
  - [ ] Evaluar las alertas contra los `_escenarios_*.csv` (detección y falsos positivos)
- [ ] **Fase 4 — Salida visual:** tablero (Power BI / Looker Studio) y resumen ejecutivo semanal.
- [ ] **Fase 5 — Empaquetado comercial:** propuesta de servicio mensual y serie de posts sobre el proceso.

**Umbrales iniciales** (`config/parametros.yml`)

| Parámetro | Valor |
|---|---|
| Alerta de suba de costo | ≥ 5% |
| Alerta de brecha vs. competencia | ≥ ±10% |
| Margen mínimo por defecto | 25% |
| IVA | 1,21 |

---

## 6. Limitaciones de los datos simulados

Este proyecto prioriza la **estructura del pipeline y la lógica de negocio** por sobre el realismo estadístico. Tenelo en cuenta al interpretar cualquier resultado:

- **Tipo de cambio simulado.** Es una caminata aleatoria con tendencia de ~1,5–2,5% mensual a partir de un valor inicial inventado. No es una cotización real.
- **Rangos de costo orientativos.** El costo inicial de cada SKU se sortea dentro de un rango por tipo de producto (con la categoría como respaldo). Los rangos son aproximados y no reflejan listas reales de proveedores.
- **Dueño simulado con reglas fijas.** La cadencia de revisión, el retraso, el traslado parcial y el redondeo siguen reglas predefinidas. Un comercio real es más errático.
- **Los casos de erosión están plantados.** Los escenarios se inyectan a propósito y con umbrales claros; en datos reales las situaciones son más ambiguas.
- **Competencia derivada del precio propio.** Los precios de competidores se generan como una desviación acotada del precio propio, no de forma independiente. Los competidores y los precios son ficticios (salvo el nombre MercadoLibre).
- **Elasticidad solo en monitoreados.** Los SKUs sin referencia de mercado no tienen efecto de precio sobre las ventas.
- **Escala de ventas ajustable y alta.** La facturación semanal simulada (~$13,8 M con IVA) es alta para una ferretería chica. Los parámetros de rotación se pueden ajustar en `04_generar_competencia_y_ventas.py`.
- **Productos discontinuados.** Venden un remanente fijo del 20% de su rotación.
- **Marcas reales, combinaciones sintéticas.** Las marcas son las del mostrador, pero algunas combinaciones producto-marca pueden no existir en la realidad.
- **Datos no aptos para decisiones comerciales.** Los hallazgos del proyecto sirven para validar el método, no para extraer conclusiones sobre el mercado real.

---

## Autor

**Máximo Pasturensi**, Data Analytics / Analytics Engineering.
Proyecto desarrollado paso a paso y documentado en [GitHub](https://github.com/maximoPasturensi/monitor-precios-ferreteria) y LinkedIn.

*¿Tenés un comercio o manejás listas de proveedores en Excel? Me interesa escuchar cómo lo resolvés hoy.*
