import math
import random
from pathlib import Path
import pandas as pd
import yaml

#-- parametros
SEED = 42
N_SEMANAS = 52
FECHA_FIN = "2026-11-23"

#tipo de cambio simulado
USD_ARS_INICIAL = 1450.0
TENDENCIA_MENSUAL = (0.015, 0.025) # rango de suba mensual
RUIDO_SEMANAL = 0.004              # desvio de ruido semanal
RUIDO_MAX = 0.010                  # tope del ruido

# moneda: % de sku en usd por categoria
PCT_USD = {"herramientas_electricas": 0.80, "sanitaria_y_plomeria": 0.30}

# rango de costo inicial en ars netos
# para skys en usd se divide por el usd inicial
RANGO_COST_ARS = {
    "tornilleria_y_fijaciones": (1_500, 9_000),
    "herramientas_manuales": (4_000, 45_000),
    "herramientas_electricas": (1_500, 180_000),
    "pinturas_y_accesorios": (2_000, 95_000),
    "sanitaria_y_plomeria": (1_500, 120_000),
    "electricidad_e_iluminacion": (700, 35_000),
    "adhesivos_y_selladores": (1_500, 14_000),
}

# Rango de costo inicial por TIPO de producto (ARS netos, escala logarítmica).
# Pisa al rango de la categoría. La clave es el comienzo del nombre del producto.
RANGO_COSTO_TIPO = {
    # tornillería
    "Tornillo Autoperforante": (2_500, 9_000),
    "Tornillo para Madera": (2_500, 9_000),
    "Tornillo Hexagonal": (3_000, 10_000),
    "Bulón con Tuerca": (2_500, 8_000),
    "Arandela Plana": (1_200, 4_000),
    "Tuerca Hexagonal": (1_500, 5_000),
    "Tarugo de Nylon": (800, 3_500),
    "Clavo de Acero": (3_000, 6_500),
    # herramientas manuales
    "Martillo Carpintero": (6_000, 18_000),
    "Destornillador Phillips": (2_500, 7_000),
    "Destornillador Plano": (2_500, 7_000),
    "Pinza Universal": (7_000, 20_000),
    "Llave Combinada": (3_000, 10_000),
    "Llave Ajustable": (8_000, 25_000),
    "Cinta Métrica": (3_500, 14_000),
    "Serrucho": (6_000, 18_000),
    "Nivel de Aluminio": (8_000, 45_000),
    # herramientas eléctricas
    "Taladro Percutor": (60_000, 110_000),
    "Amoladora Angular": (40_000, 150_000),
    "Atornillador Inalámbrico": (60_000, 180_000),
    "Sierra Circular": (70_000, 180_000),
    "Lijadora Orbital": (40_000, 100_000),
    "Mecha Widia": (1_500, 6_000),
    "Disco de Corte": (1_500, 6_000),
    "Disco de Desbaste": (2_500, 9_000),
    # pinturas
    "Látex Interior Blanco": (18_000, 95_000),
    "Látex Exterior": (20_000, 95_000),
    "Esmalte Sintético Brillante": (6_000, 45_000),
    "Barniz Marino": (9_000, 38_000),
    "Rodillo de Lana": (3_000, 9_000),
    "Pincel de Cerda": (1_500, 7_000),
    "Cinta de Enmascarar": (1_500, 5_000),
    "Aguarrás": (2_500, 14_000),
    # sanitaria
    "Canilla Mezcladora Cocina": (25_000, 70_000),
    "Flexible de Conexión": (2_500, 7_000),
    "Codo PVC": (1_500, 5_000),
    "Caño PVC Cloacal": (8_000, 30_000),
    "Cinta Teflón": (1_500, 4_000),
    "Sifón Doble": (4_000, 15_000),
    "Llave de Paso": (5_000, 18_000),
    "Tanque de Agua": (60_000, 120_000),
    "Manguera Reforzada": (1_500, 5_000),
    # electricidad
    "Cable Unipolar": (700, 3_500),
    "Cable Taller": (1_200, 6_500),
    "Lámpara LED": (1_500, 6_000),
    "Tira LED": (8_000, 28_000),
    "Tomacorriente Doble": (3_500, 12_000),
    "Llave Térmica": (6_000, 18_000),
    "Interruptor Diferencial": (25_000, 55_000),
    "Cinta Aisladora": (1_000, 3_500),
    "Zapatilla 5 Tomas": (6_000, 20_000),
    # adhesivos
    "Silicona Neutra": (4_500, 9_000),
    "Silicona Acética": (3_500, 7_500),
    "Adhesivo de Contacto": (3_500, 25_000),
    "Adhesivo Epoxi Bicomponente": (2_500, 7_000),
    "Pegamento Instantáneo": (1_500, 4_000),
    "Sellador Poliuretánico": (9_000, 22_000),
    "Espuma de Poliuretano": (6_500, 13_000),
}

# Evolucion de costos
SALTO_ARS = (0.02, 0.05)    # suba por actualizacion en lista de ARS
INTERVALO_ARS = (4, 8)      # semanas entre actualizaciones en ARS
PROB_AJUSTE_USD = 0.03      # prob semanal de ajuste en usd
AJUSTE_USD = (0.02, 0.04)   # magnitud del ajuste de USD

# Escenarios plantados
N_ESCENARIOS = 15
VENTANA = 3
SUBA_ESC_ARS = (0.055, 0.12) # el piso queda por encima del 5% para absorber redondeos
SUBA_ESC_USD = (0.08, 0.14)  # mayor, para que el costo en ARS tambien supere el umbral
MARGEN_VENTANA = 0.005       # saltos no planteados en la ventana: tope = umbral - 0.5 pp

RAIZ = Path(__file__).resolve().parent.parent
RUTA_YAML = RAIZ / "config" / "parametros.yml"
RUTA_PRODUCTOS = RAIZ / "data" / "raw" / "productos.csv"
RUTA_TC = RAIZ / "data" / "raw" / "tipo_cambio.csv"
RUTA_COSTOS = RAIZ / "data" / "raw" / "costos_proveedor.csv"
RUTA_ESC = RAIZ / "data" / "raw" / "_escenarios_costos.csv"

# -- funciones
def cargar_config():
    """Lee catagorias y umbral de suba de costo desde parametros.yml"""
    with open(RUTA_YAML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return set(cfg["margenes_por_categoria"]), cfg["negocio"]["umbral_suba_costo"]

def rango_costo(nombre, categoria):
    """Rango (min, max) en ARS por tipo de producto; respaldo: el de categoria"""
    tipos = [t for t in RANGO_COSTO_TIPO if nombre.startswith(t + " ")]
    if tipos:
        return RANGO_COSTO_TIPO[max(tipos, key=len)]
    return RANGO_COST_ARS[categoria]

def generar_tipo_cambio(fechas, rng):
    """Camina aleatoria multiplicativa con tendencia creciente"""
    valores = [USD_ARS_INICIAL]
    for _ in range(1, len(fechas)):
        mensual = rng.uniform(*TENDENCIA_MENSUAL)
        semanal = (1+ mensual) ** (12 / 52) - 1
        ruido = max(-RUIDO_MAX, min(RUIDO_MAX, rng.gauss(0, RUIDO_SEMANAL)))
        valores.append(valores[-1] * (1 + semanal + ruido))
    return pd.DataFrame({"fecha": fechas, "usd_ars": [round(v, 4) for v in valores]})

def asignar_monedas(productos, rng):
    """Moneda fija por SKU; cantidad exacta de USD por categoria."""
    monedas = {}
    for cat, grupo in productos.groupby("categoria"):
        skus = grupo["sku"].tolist()
        rng.shuffle(skus)
        n_usd = round(len(skus) * PCT_USD.get(cat, 0.0))
        for i, sku in enumerate(skus):
            monedas[sku] = "USD" if i < n_usd else "ARS"
    return monedas

def planear_escenarios(productos, monedas, n_semanas, rng):
    """ Elige 15 skus activos, repartidos por categoria y define en que
    semana de la ventana final y de que magnitud es su suba"""
    activos = productos[productos["activo"]]
    elegidos = []
    for cat in sorted(activos["categoria"].unique()):
        sub = activos[activos["categoria"] == cat]
        mon = sub.loc[sub["monitoreado_competencia"], "sku"].tolist()
        no_mon = sub.loc[~sub["monitoreado_competencia"], "sku"].tolist()
        rng.shuffle(mon)
        rng.shuffle(no_mon)
        elegidos += mon[:1] + no_mon[:1]

    usados = set(elegidos)
    restantes = [s for s in activos.loc[~activos["monitoreado_competencia"], "sku"]
                 if s not in usados]
    rng.shuffle(restantes)
    elegidos = (elegidos + restantes)[:N_ESCENARIOS]

    ini_ventana = n_semanas - VENTANA
    escenarios = {}
    for sku in elegidos:
        rango = SUBA_ESC_USD if monedas[sku] == "USD" else SUBA_ESC_ARS
        escenarios[sku] = {
            "idx": ini_ventana + rng.randrange(VENTANA),
            "suba": rng.uniform(*rango),
        }
    return escenarios

def simular_costos_sku(sku, moneda, costo_ini, fechas, rng, escenario, umbral):
    n = len(fechas)
    ini_ventana = n - VENTANA
    costo = costo_ini
    filas = [(sku, fechas[0], costo, moneda)]
    proximo = rng.randint(1, INTERVALO_ARS[1]) if moneda == "ARS" else None

    for i in range(1, n):
        en_ventana = i >= ini_ventana
        nuevo = costo

        if escenario is not None and en_ventana:
            if i == escenario["idx"]:
                nuevo = round(costo * (1 + escenario["suba"]), 2)
        elif moneda == "ARS":
            if i == proximo:
                tope = umbral - MARGEN_VENTANA if en_ventana else SALTO_ARS[1]
                nuevo = round(costo * (1 + rng.uniform(SALTO_ARS[0], tope)), 2)
                proximo = i + rng.randint(*INTERVALO_ARS)
        elif not en_ventana and rng.random() < PROB_AJUSTE_USD:
                signo = rng.choice([-1, 1])
                nuevo = round(costo * (1 + signo * rng.uniform(*AJUSTE_USD)), 2)

        if nuevo != costo:
            filas.append((sku, fechas[i], nuevo, moneda))
            costo = nuevo
    return filas

def generar_costos(productos, monedas, escenarios, fx0, fechas, umbral, rng):
    filas = []
    for p in productos.itertuples(index=False):
        lo, hi = rango_costo(p.nombre, p.categoria)
        costo_ars = math.exp(rng.uniform(math.log(lo), math.log(hi)))
        moneda = monedas[p.sku]
        costo_ini = round(costo_ars / fx0 if moneda == "USD" else costo_ars, 2)
        filas += simular_costos_sku(
            p.sku, moneda, costo_ini, fechas, rng, escenarios.get(p.sku), umbral
        )
    return pd.DataFrame(
        filas, columns=["sku", "fecha", "costo_unitario_neto", "moneda"]
    )

def serie_en_ars(costos, tc, fechas):
    """Costo vigente semana a semana, convertido a ARS (usd x tipo de cambio)"""
    ancho = (costos.pivot(index="fecha", columns="sku", values="costo_unitario_neto")
             .reindex(fechas).ffill())
    monedas = costos.groupby("sku")["moneda"].first()
    usd = monedas.index[monedas == "USD"]
    fx = tc.set_index("fecha")["usd_ars"]
    ancho[usd] = ancho[usd].mul(fx, axis=0)
    return ancho

def validar(productos, tc, costos, esc, fechas, umbral, cats_yaml):
    ini = len(fechas) - VENTANA

    #calendario y tipos de cambio
    assert len(fechas) == N_SEMANAS, "Calendario != 52 semanas"
    assert fechas[-1] == pd.Timestamp(FECHA_FIN), "El calendario no termina en FECHA_FIN"
    assert (fechas.day_of_week == 0).all(), "Hay fechas que no son lunes"
    assert len(tc) == N_SEMANAS and tc["fecha"].is_unique, "tipo_cambio mal formado"
    assert (tc["usd_ars"] > 0).all(), "Tipo de cambio <= 0"
    meses = (N_SEMANAS - 1) * 12 / 52
    tendencia = (tc["usd_ars"].iloc[-1] / tc["usd_ars"].iloc[0]) ** (1 / meses) - 1
    assert 0.010 <= tendencia <= 0.030, f"Tendencia mensual fuera de rango: {tendencia:.2%}"

    # costos: las 4 validaciones pedidas
    assert not costos.duplicated(["sku", "fecha"]).any(), "Duplicados en (sku, fecha)"
    assert set(costos["sku"]) == set(productos["sku"]), "SKUs de costos != productos.csv"
    assert (costos["costo_unitario_neto"] > 0).all(), "Hay costos <= 0"
    assert set(costos["moneda"]) <= {"ARS", "USD"}, "Moneda invalida"
    assert (costos.groupby("sku")["moneda"].nunique() == 1).all(), "SKU con mas de una moneda"

    #costos: coherencia del grano
    assert costos["fecha"].isin(fechas).all(), "Fechas fuera del calendario"
    assert (costos.groupby("sku")["fecha"].min() == fechas[0]).all(), "Falta fila inicial"
    cambios = (costos.sort_values(["sku", "fecha"])
               .groupby("sku")["costo_unitario_neto"].diff().dropna())
    assert (cambios != 0).all(), "Hay filas sin cambio de costo"

    # moneda por categoria
    por_sku = costos.drop_duplicates("sku").merge(productos[["sku", "categoria"]], on="sku")
    for cat, g in por_sku.groupby("categoria"):
        esperado = round(len(g) * PCT_USD.get(cat, 0.0))
        assert (g["moneda"] == "USD").sum() == esperado, f"Reparto de moneda incorrecta en {cat}"
    assert set(por_sku["categoria"]) <= cats_yaml, "Categoria fuera del YAML"

    # costo inicial dentro del rango del tipo (en ARS, al dolar inicial)
    inicial = costos.sort_values("fecha").drop_duplicates("sku").set_index("sku")
    fx0 = tc["usd_ars"].iloc[0]
    ini_ars = inicial["costo_unitario_neto"] * inicial["moneda"].map({"ARS": 1.0, "USD": fx0})
    for p in productos.itertuples(index=False):
        assert any(p.nombre.startswith(t + " ") for t in RANGO_COSTO_TIPO), (
            f"Tipo sin rango en RANGO_COSTO_TIPO: {p.nombre}"
        )
        lo, hi = rango_costo(p.nombre, p.categoria)
        assert lo * 0.98 <= ini_ars[p.sku] <= hi * 1.02, f"Costo inicial fuera de rango: {p.sku}"

    # escenarios: variacion en ARS entre la semana previa a la venta y la ultima
    assert len(esc) == N_ESCENARIOS and esc["sku"].is_unique, "Escenarios mal definidos"
    assert set(esc["sku"]) <= set(productos.loc[productos["activo"], "sku"]), "Escenario inactivo"
    cat_esc = productos.set_index("sku").loc[esc["sku"], "categoria"]
    assert cat_esc.nunique() >= 5, "Escenarios concentrados en pocas categorias"
    ars = serie_en_ars(costos, tc, fechas)
    variacion = ars.iloc[-1] / ars.iloc[ini - 1] - 1
    assert (variacion[esc["sku"]] >= umbral).all(), "Escenario con suba < umbral"
    assert (variacion.drop(esc["sku"]) < umbral).all(), "SKU no plateado supera el umbral"

def main():
    rng = random.Random(SEED)
    cats_yaml, umbral = cargar_config()
    assert set(RANGO_COST_ARS) == cats_yaml, "RANGO_COSTO_ARS no coincide con el YAML"

    productos = pd.read_csv(RUTA_PRODUCTOS)
    fechas = pd.date_range(end=FECHA_FIN, periods=N_SEMANAS, freq="W-MON")

    tc = generar_tipo_cambio(fechas, rng)
    monedas = asignar_monedas(productos, rng)
    escenarios = planear_escenarios(productos, monedas, len(fechas), rng)
    costos = generar_costos(
        productos, monedas, escenarios, tc["usd_ars"].iloc[0], fechas, umbral, rng
    )
    esc = pd.DataFrame({
        "sku": sorted(escenarios),
        "tipo_escenario": [f"suba_proveedor_{monedas[s].lower()}" for s in sorted(escenarios)],
    })

    validar(productos, tc, costos, esc, fechas, umbral, cats_yaml)

    RUTA_TC.parent.mkdir(parents=True, exist_ok=True)
    tc.to_csv(RUTA_TC, index=False, date_format="%Y-%m-%d", float_format="%.4f")
    costos.to_csv(RUTA_COSTOS, index=False, date_format="%Y-%m-%d", float_format="%.2f")
    esc.to_csv(RUTA_ESC, index=False)

    print(f"OK: {len(tc)} semanas -> {RUTA_TC.relative_to(RAIZ)}")
    print(f"OK: {len(costos)} filas de costos -> {RUTA_COSTOS.relative_to(RAIZ)}")
    print(f"OK: {len(esc)} escenarios -> {RUTA_ESC.relative_to(RAIZ)}\n")
    print("SKUs por moneda:\n", costos.drop_duplicates("sku")["moneda"].value_counts(), "\n")
    print("Escenarios por tipo:\n", esc["tipo_escenario"].value_counts())

if __name__ == "__main__":
    main()


