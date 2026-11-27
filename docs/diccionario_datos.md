# Diccionario de Datos — Monitor de Precios y Márgenes (Ferretería)

## 1. `productos` (Catálogo maestro)
| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador único del producto (PK). |
| `nombre` | `VARCHAR` | Descripción comercial del artículo (ej. "Taladro Percutor 13mm 750W"). |
| `categoria` | `VARCHAR` | Rubro del producto (mapea con `config/parametros.yml`). |
| `marca` | `VARCHAR` | Marca fabricante del artículo. |
| `proveedor` | `VARCHAR` | Proveedor principal que abastece el SKU. |
| `unidad_medida` | `VARCHAR` | *(Extra)* Unidad de venta (unidad, caja, metro, litro) — evita comparar precios de un tornillo suelto contra una caja de 100. |
| `activo` | `BOOLEAN` | *(Extra)* Indica si el SKU sigue vigente en catálogo — evita disparar alertas sobre productos discontinuados. |

## 2. `costos_proveedor` (Historial de costos de compra)
| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto (FK a `productos`). |
| `fecha` | `DATE` | Fecha de vigencia de la lista de precios del proveedor. |
| `costo_unitario_neto` | `DECIMAL(12,2)` | Costo unitario sin IVA informado por el proveedor. |
| `moneda` | `VARCHAR` | *(Extra)* Moneda de origen (`ARS` o `USD`) — clave en ferretería donde herramientas y sanitarios suelen cotizar en dólar oficial/billete. |

## 3. `precios_propios` (Historial de precios de venta al público)
| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto (FK a `productos`). |
| `fecha` | `DATE` | Fecha en la que rige el precio de venta. |
| `precio_venta_final` | `DECIMAL(12,2)` | Precio final de mostrador/web (con IVA incluido). |

## 4. `precios_competencia` (Relevamiento de mercado)
| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto comparable (FK a `productos`). |
| `fecha` | `DATE` | Fecha en la que se relevó el precio externo. |
| `competidor` | `VARCHAR` | Nombre del competidor o canal (ej. "MercadoLibre", "Ferretería Norte"). |
| `precio_competidor_final` | `DECIMAL(12,2)` | Precio final publicado por el competidor (con IVA). |
| `disponible` | `BOOLEAN` | *(Extra)* Indica si el competidor tiene stock — evita bajar precios para igualar a alguien que publicó barato pero no tiene mercadería. |

## 5. `ventas` (Historial de rotación semanal/diaria)
| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `sku` | `VARCHAR` | Identificador del producto vendido (FK a `productos`). |
| `fecha` | `DATE` | Fecha de la venta o cierre semanal. |
| `unidades_vendidas` | `INTEGER` | Cantidad de unidades comercializadas en el período. |
| `ingreso_total_final` | `DECIMAL(12,2)` | *(Extra)* Facturación bruta real de la línea — permite detectar ventas con descuentos de mostrador frente al precio de lista. |
