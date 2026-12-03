"""
este archivo genera data/raw/precios_propios.csv (historial de precios
de venta con iva) y data/raw/_escenarios_precios.csv (verdad de refe
rencia para validar alertas) depende de: productos.csv, costos_proveedor
.csv, tipo_cambio.csv y _escenarios_costos.csv (generador por los scripts
01 y 02)
"""
import math
import random
from pathlib import Path
import pandas as pd
import yaml

# --- parametros
SEED = 42
N_SEMANAS = 52
FECHA_FIN = "2026-11-23"
VENTANA = 3

# margen del duenio
COLCHON = 0.05                  # apunta a: margen minimo de la categoria + 5 pp
DESV_INICIAL = 0.03             # margen inicial normal: objetivo del duenio + 3 pp
PCT_DESCUIDADOS = 0.10          # SKUs que el duenio casi no revisa
DESCUIDO_BAJO = (0.04, 0.08)    # estps arramcam 4-8 pp por debajo del minimo

# comportamiento de revision
CADENCIA_CATEGORIA = (2, 4) # semanas entre revisiones de precios por categoria
CADENCIA_USD = (6, 8)    # semanas entre revisiones de un SKU en USD
PRIMERA_REV_DESCUIDADOS = (6, 16) # semana de su primera revision
INTERVALO_DESCUIDADOS = 26 # y la segunda, 26 semanas despues
LAG = (1, 3) # semanas de retraso con que ve el costo
TRASLADO = (0.70, 1.00) # % de la brecha que traslada al precio

# Validacion: % de SKUs activos bajo el margen minimo en la ultima semana
MIN_BAJO, MAX_BAJO = 0.10, 0.25

RAIZ = Path(__file__).resolve().parent.parent
RUTA_YAML = RAIZ / "config" / "parametros.yml"
RUTA_PRODUCTOS = RAIZ / "data" / "raw" / "productos.csv"
RUTA_COSTOS = RAIZ / "data" / "raw" / "costos_proveedor.csv"
RUTA_TC = RAIZ / "data" / "raw" / "tipo_cambio.csv"
RUTA_ESC_COSTOS = RAIZ / "data" / "raw" / "_escenarios_costos.csv"
RUTA_PRECIOS = RAIZ / "data" / "raw" / "precios_propios.csv"
RUTA_ESC = RAIZ / "data" / "raw" / "_escenarios_precios.csv"

# --- funciones
def cargar_config():
    """Lee IVA y margen minimo por categoria desde parametros.yml"""
    with open(RUTA_YAML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg["negocio"]["iva"], cfg["margenes_por_categoria"]

def redondear(precio):
    """Redondeo comercia del precio final: paso de $10, $50 o $100 segun rango"""
    paso = 10 if precio < 2_000 else 50 if precio < 20_000 else 100
    return float(math.floor(precio / paso + 0.5) * paso)

def costos_en_ars(costos, tc, fechas):
    """Costo vigente semana a semana (filas) por SKU (columnas) en ARS"""
    ancho = (costos.pivot(index="fecha", columns="sku", values="costo_unitario_neto")
             .reindex(fechas).ffill())
    monedas = costos.groupby("sku")["moneda"].first()
    usd = monedas.index[monedas == "USD"]
    ancho[usd] = ancho[usd].mul(tc.set_index("fecha")["usd_ars"], axis=0)
    return ancho

def elegir_descuidados(productos, esc_skus, rng):
    """SKUs activos (fuera de los escenarios de costo) que el duenio casi no revisa"""
    candidatos = productos.loc[
        productos["activo"] & ~productos["sku"].isin(esc_skus), "sku"
    ].tolist()
    return set(rng.sample(candidatos, round(PCT_DESCUIDADOS * len(productos))))

def cadencias_por_categoria(categorias, rng):
    """(cadencia, fase) fijas por categoria: el duenio remarca por rubro"""
    cad = {}
    for cat in sorted(categorias):
        c = rng.randint(*CADENCIA_CATEGORIA)
        cad[cat] = (c, rng.randrange(c))
    return cad

def semanas_de_revision(n, es_usd, es_descuidado, cad_cat, rng):
    """Conjunto de semanas (indices 1..n-1) en que el duenio revisa este SKU"""
    if es_descuidado:
        primera = rng.randint(*PRIMERA_REV_DESCUIDADOS)
        return {primera, primera + INTERVALO_DESCUIDADOS}
    if es_usd:
        cad = rng.randint(*CADENCIA_USD)
        fase = rng.randrange(cad)
    else:
        cad, fase = cad_cat
    return {i for i in range(1, n) if i % cad == fase}

def simular_precios_sku(sku, serie, m0, m_dueno, revisiones, bloqueo_desde, fechas, iva, rng):
    """
    Devuelve las filas (sku, fecha, precio_final) de un SKU, solo registra fila
    cuando el precio cambia (mas la fila inicial) En cada revision: ve el costo
    de 1-3 semanas atras, calcula el precio que daria el margen del duenio y
    traslada 70-100% de la brecha, solo sube bloqueo_desde: desde esa semana no
    hay revisiones (escenarios de costo)
    """
    precio = redondear(serie[0] / (1 - m0) * iva)
    filas = [(sku, fechas[0], precio)]
    for i in range(1, len(fechas)):
        if i not in revisiones:
            continue
        if bloqueo_desde is not None and i >= bloqueo_desde:
            continue
        costo_visto = serie[max(0, i - rng.randint(*LAG))]
        objetivo = costo_visto / (1 - m_dueno) * iva
        if objetivo <= precio:
            continue
        nuevo = redondear(precio + rng.uniform(*TRASLADO) * (objetivo - precio))
        if nuevo > precio:
            filas.append((sku, fechas[i], nuevo))
            precio = nuevo
    return filas

def generar_precios(productos, serie, monedas, margenes, esc_skus, descuidados, iva, fechas, rng):
    n = len(fechas)
    bloqueo = n - VENTANA
    cad_cat = cadencias_por_categoria(margenes.keys(), rng)
    filas = []
    for p in productos.itertuples(index=False):
        minimo = margenes[p.categoria]
        m_dueno = minimo + COLCHON
        es_desc = p.sku in descuidados
        if es_desc:
            m0 = minimo - rng.uniform(*DESCUIDO_BAJO)
        else:
            m0 = m_dueno + rng.uniform(-DESV_INICIAL, DESV_INICIAL)
        revs = semanas_de_revision(n, monedas[p.sku] == "USD", es_desc, cad_cat[p.categoria], rng)
        filas += simular_precios_sku(
            p.sku, serie[p.sku].to_numpy(), m0, m_dueno, revs, bloqueo if p.sku in
            esc_skus else None, fechas, iva, rng,
        )
    return pd.DataFrame(filas, columns=["sku", "fecha", "precio_venta_final"])

def matriz_margen(precios, serie, fechas, iva):
    """Margen bruto sobre precio neta, semana a semana por SKU"""
    p = (precios.pivot(index="fecha", columns="sku", values="precio_venta_final")
         .reindex(fechas).ffill())
    return 1 - serie * iva / p

def pct_bajo_minimo(productos, margen, margenes):
    """% de skuS activos con margen final por debajo del minimo de su categoria."""
    act = productos[productos["activo"]]
    minimo = act["categoria"].map(margenes).to_numpy()
    final = margen.iloc[-1][act["sku"].tolist()].to_numpy()
    return float((final < minimo).mean())

def armar_escenarios(esc_costos, descuidados, productos, margen, margenes):
    """Tabla de verdad de referencia: margen antes de la ventana vs final"""
    ini = len(margen) - VENTANA
    cat = productos.set_index("sku")["categoria"]
    filas = [(s, "suba_costo_sin_traslado") for s in esc_costos["sku"]]
    filas += [(s, "precio_desactualizado") for s in sorted(descuidados)]
    df = pd.DataFrame(filas, columns=["sku", "tipo_escenario"])
    df["margen_minimo"] = df["sku"].map(cat).map(margenes)
    df["margen_antes"] = [round(margen.iloc[ini - 1][s], 4) for s in df["sku"]]
    df["margen_final"] = [round(margen.iloc[-1][s], 4) for s in df["sku"]]
    df["bajo_minimo_final"] = df["margen_final"] < df["margen_minimo"]
    return df

def validar(productos, precios, margen, esc, esc_costos, descuidados, fechas, margenes):
    n = len(fechas)
    cat = productos.set_index("sku")["categoria"]

    # estructura y grano
    assert not precios.duplicated(["sku", "fecha"]).any(), "duplicados en (sku, fecha)"
    assert set(precios["sku"]) == set(productos["sku"]), "SKUs de precios != productos.csv"
    assert (precios["precio_venta_final"] > 0).all(), "Hay precios <= 0"
    assert precios["fecha"].isin(fechas).all(), "Fechas fuera del calendario"
    assert (precios.groupby("sku")["fecha"].min() == fechas[0]).all(), "Falta fila inicial"
    cambios = (precios.sort_values(["sku", "fecha"])
            .groupby("sku")["precio_venta_final"].diff().dropna())
    assert (cambios > 0).all(), "Hay filas sin suba de precio"

    # margen inicial: normales cerca del objetivo del duenio; descuidados bajo el minimo
    m0 = margen.iloc[0]
    normales = [s for s in productos["sku"] if s not in descuidados]
    for c, minimo in margenes.items():
        skus = [s for s in normales if cat[s] == c]
        mediana = m0[skus].median()
        assert abs(mediana - (minimo + COLCHON)) <= 0.02, (
            f"Margen inicial mediano en {c}: {mediana:.3f} (esperado ~{minimo + COLCHON:.3f})" 
        )
    assert all(m0[s] < margenes[cat[s]] for s in descuidados), "Descuidado que arranca sano"

    # escenarios de costo: sin revision de precios en la ventana final, y el margen cae
    assert set(esc_costos["sku"]) <= set(esc["sku"]), "Faltan escenarios en la tabla"
    en_ventana = precios[precios["sku"].isin(esc_costos["sku"]) & precios["fecha"].isin(fechas[n - VENTANA:])]
    assert en_ventana.empty, "Escenario con cambio de precio en la ventana final"
    suba = esc[esc["tipo_escenario"] == "suba_costo_sin_traslado"]
    assert (suba["margen_final"] < suba["margen_antes"]).all(), "Escenario sin caida de margen"

    # erosion creible, no apocaliptica
    bajo = pct_bajo_minimo(productos, margen, margenes)
    assert MIN_BAJO <= bajo <= MAX_BAJO, (
        f"{bajo:.1%} de SKUs activos bajo el minimo (esperado {MIN_BAJO:.0%}-{MAX_BAJO:.0%}) "
        "Si es bajo, subi PCT_DESCUIDADOS o baja COLCHON; si es alto, al reves"
    )

def main():
    rng = random.Random(SEED)
    iva, margenes = cargar_config()

    productos = pd.read_csv(RUTA_PRODUCTOS)
    costos = pd.read_csv(RUTA_COSTOS, parse_dates=["fecha"])
    tc = pd.read_csv(RUTA_TC, parse_dates=["fecha"])
    esc_costos = pd.read_csv(RUTA_ESC_COSTOS)
    fechas = pd.date_range(end=FECHA_FIN, periods=N_SEMANAS, freq="W-MON")

    assert set(productos["categoria"]) == set(margenes), "categorias != YAML"
    serie = costos_en_ars(costos, tc, fechas)
    assert not serie.isna().any().any(), "Serie de costos con huecos"
    monedas = costos.groupby("sku")["moneda"].first()

    esc_skus = set(esc_costos["sku"])
    descuidados = elegir_descuidados(productos, esc_skus, rng)
    precios = generar_precios(
        productos, serie, monedas, margenes, esc_skus, descuidados, iva, fechas, rng
    )
    margen = matriz_margen(precios, serie, fechas, iva)
    esc = armar_escenarios(esc_costos, descuidados, productos, margen, margenes)

    validar(productos, precios, margen, esc, esc_costos, descuidados, fechas, margenes)

    precios.to_csv(RUTA_PRECIOS, index=False, date_format="%Y-%m-%d", float_format="%.2f")
    esc.to_csv(RUTA_ESC, index=False)

    cat = productos.set_index("sku")["categoria"]
    print(f"OK: {len(precios)} filas de precios -> {RUTA_PRECIOS.relative_to(RAIZ)}")
    print(f"OK: {len(esc)} escenarios -> {RUTA_ESC.relative_to(RAIZ)}\n")
    print(f"SKUs activos bajo el minimo (ultima semana): {pct_bajo_minimo(productos, margen, margenes):.1%}")
    print(f"Escenarios bajo el mínimo al final:\n{esc.groupby('tipo_escenario')['bajo_minimo_final'].agg(['sum', 'count'])}\n")
    resumen = pd.DataFrame({
        "minimo": pd.Series(margenes),
        "margen_inicial_mediano": margen.iloc[0].groupby(cat).median(),
        "margen_final_mediano": margen.iloc[-1].groupby(cat).median(),
    }).round(3)
    print("Margen por categoria:\n", resumen)

if __name__ == "__main__":
    main()