# Diccionario de Datos — Monitor de Precios y Márgenes (Ferretería)

## Convenciones generales
- **Capa Raw / Ingesta:** Los precios llegan y se almacenan tal cual vienen (con IVA cuando corresponda). El cálculo de precios netos (`precio_final / iva`) y conversiones de moneda se realizan en la capa de transformación (`staging` / `marts`) para mantener trazabilidad y reproducibilidad.
- **Categorías cerradas:** `productos.categoria` solo acepta las 7 claves exactas definidas en `config/parametros.yml`:
  `tornilleria_y_fijaciones`, `herramientas_manuales`, `herramientas_electricas`, `pinturas_y_accesorios`, `sanitaria_y_plomeria`, `electricidad_e_iluminacion`, `adhesivos_y_selladores`.

---

## 1. `productos` (Catálogo maestro)
- **Grano / clave:** Una fila por `sku` (PK).

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador único del producto (PK). |
| `nombre` | `VARCHAR` | Descripción comercial del artículo. |
| `categoria` | `VARCHAR` | Categoría cerrada (debe coincidir con las 7 claves de `config/parametros.yml`). |
| `marca` | `VARCHAR` | Marca fabricante del artículo. |
| `proveedor` | `VARCHAR` | Proveedor principal que abastece el SKU. |
| `unidad_medida` | `VARCHAR` | *(Extra)* Unidad de venta (unidad, caja, metro, litro) para evitar comparar escalas distintas. |
| `activo` | `BOOLEAN` | *(Extra)* Indica si el SKU está vigente en catálogo. |
| `monitoreado_competencia` | `BOOLEAN` | *(Nueva)* `TRUE` en los ~30–50 SKUs con seguimiento de competencia; distingue "sin seguimiento" de "sin dato". |

---

## 2. `costos_proveedor` (Historial de costos de compra)
- **Grano / clave:** Una fila por `(sku, fecha)`, donde `fecha` es la fecha de vigencia desde la cual rige el costo hasta el siguiente registro del mismo `sku`.

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto (FK a `productos`). |
| `fecha` | `DATE` | Fecha de vigencia desde la que aplica el costo. |
| `costo_unitario_neto` | `DECIMAL(12,2)` | Costo unitario sin IVA en la `moneda` indicada. |
| `moneda` | `VARCHAR` | *(Extra)* Moneda del costo (`ARS` o `USD`). Si es `USD`, se convierte a ARS usando `tipo_cambio` antes de evaluar alertas. |

---

## 3. `precios_propios` (Historial de precios de venta al público)
- **Grano / clave:** Una fila por `(sku, fecha)`, donde `fecha` indica vigencia desde y el precio rige hasta el siguiente registro del mismo `sku`.

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto (FK a `productos`). |
| `fecha` | `DATE` | Fecha de vigencia desde la que rige el precio de venta. |
| `precio_venta_final` | `DECIMAL(12,2)` | Precio final al público (con IVA incluido), tal cual ingresa en raw. |

---

## 4. `precios_competencia` (Relevamiento de mercado)
- **Grano / clave:** Una fila por `(sku, fecha, competidor)`.

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto comparable (FK a `productos`). |
| `fecha` | `DATE` | Fecha en la que se relevó el precio externo. |
| `competidor` | `VARCHAR` | Nombre del competidor o canal de referencia. |
| `precio_competidor_final` | `DECIMAL(12,2)` | Precio final publicado por el competidor (con IVA). |
| `disponible` | `BOOLEAN` | *(Extra)* Indica si el producto figura disponible en el competidor. |

---

## 5. `ventas` (Historial de rotación semanal)
- **Grano / clave:** Semanal, una fila por `(sku, fecha)`, donde `fecha` representa el lunes de la semana correspondiente.

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto vendido (FK a `productos`). |
| `fecha` | `DATE` | Lunes de la semana a la que corresponde el cierre de ventas. |
| `unidades_vendidas` | `INTEGER` | Cantidad de unidades vendidas en esa semana. |
| `ingreso_total_final` | `DECIMAL(12,2)` | *(Extra)* Facturación bruta real de la línea en la semana (con IVA). |

---

## 6. `tipo_cambio` (Referencia semanal USD/ARS)
- **Grano / clave:** Una fila por `fecha` (frecuencia semanal, alineada al lunes de cada semana).

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `fecha` | `DATE` | Fecha de referencia semanal (lunes de la semana). |
| `usd_ars` | `DECIMAL(12,4)` | Cotización de referencia en pesos por dólar estadounidense para convertir costos en `USD`. |
