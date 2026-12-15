"""
04_generar_competencia_y_ventas.py
Genera data/raw/precios_competencia.csv, data/raw/ventas,csv y data/raw/_escenarios_
competencia.csv (verdad de referencia para la alerta de brecha). Depende de: productos.csv
y precios_propios.csv (scripts 01 y 03) Reproducible: semilla fija. Valida contra config/
parametros.yml
"""
import math
import random
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

#--- parametros
SEED = 42
N_SEMANAS = 52
FECHA_FIN = "2026-11-23"

# Competencia (nombres ficticios, salvo ML)
COMPETIDORES = ["MercadoLibre", "Ferreteria Industrial Avenida", "Mayorista Conurbano Sur"]
SESGO = { # diferencia estructural tipica de cada competidor frente a tu precio
    "MercadoLibre": -0.02,
    "Ferreteria Industrial Avenida": 0.02,
    "Mayorista Conurbano Sur": -0.01,
}
FRECUENCIA_RELEVAMIENTO = 2 # semanas entre relevamiento
TOPE_BRECHA_BASE = 0.07     # el precio base nunca se aleja mas de +7% del propio
PROB_SIN_STOCK = 0.08       # % de relevamientos con competidor sin stock

#Escenarios plantados (solo nombre SKUs monitoreados)
N_CARO, N_BARATO, N_SIN_STOCK = 8, 6, 4
CARO_U = (0.13, 0.22)       # competidores quedan 13-22% por debajo de tu precio
BARATO_V = (0.16, 0.28)     # competidores quedan 16-28% por encima de tu precio
RUIDO_ESC = 0.02            # variacion entre competidores dentro de un escenario
RAMPA = (1.0, 0.6, 0.3)     # intensidad en los ultimos 3 relevamientos (ultimo primero)
TRAMPA_DESC = (0.25, 0.30)  # competidor sin stock: 25-30% por debajo de tu precio

# Ventas
PCT_A, PCT_B = 0.22, 0.30   # clase A (alta rotacion), B y el resto es C
BASE_SEMANAL = {"A": (6, 30), "B": (2, 8), "C": (0.2, 2)} # unidades/semana (a $5.000)
PESO_CLASE_A = {    # mas peso = mas probable que el rubro tenga SKUs de clase A
    "tornilleria_y_fijaciones": 3.0,
    "adhesivos_y_selladores": 2.0,
    "electricidad_e_iluminacion": 2.0,
    "pinturas_y_accesorios": 1.5,
    "sanitaria_y_plomeria": 1.5,
    "herramientas_manuales": 1.5,
    "herramientas_electricas": 0.5,
}
FACTOR_INACTIVO = 0.2   # los discontinuados venden remanente
ELASTICIDAD = 1.5       # unidades (precio propio / mercado) ** -ELASTICIDAD
LIM_ELAST = (0.5, 1.6)
PROB_DESC, MAX_DESC = 0.15, 0.05 # descuentro de mostrador

# Validacion: % de unidades que explica el 25% de SKUs con mas rotacion
MIN_CONC, MAX_CONC = 0.55, 0.92

RAIZ = Path(__file__).resolve().parent.parent
RUTA_YAML = RAIZ / "config" / "parametros.yml"
RUTA_PRODUCTOS = RAIZ / "data" / "raw" / "productos.csv"
RUTA_PRECIOS = RAIZ / "data" / "raw" / "precios_propios.csv"
RUTA_COMP = RAIZ / "data" / "raw" / "precios_competencia.csv"
RUTA_VENTAS = RAIZ / "data" / "raw" / "ventas.csv"
RUTA_ESC = RAIZ / "data" / "raw" / "_escenarios_competencia.csv"

# --- utilidades
def cargar_config():
    """Lee el umbral de brecha y las categorias desde parametros.yml"""
    with open(RUTA_YAML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg["negocio"]["umbral_brecha_competencia"], set(cfg["margenes_por_categoria"])

def redondear(precio):
    """Redondeo comercial del precio final (igual que en 03): paso de $10, $50 o $100"""
    paso = 10 if precio < 2_000 else 50 if precio < 20_000 else 100
    return float(math.floor(precio / paso + 0.5) * paso)

def acotar(x, lo, hi):
    return max(lo, min(hi, x))

# --- competencia
def planear_escenarios(monitoreados, rng):
    """Reparte los SKUs monitoreados en escenarios (sin solaparse)"""
    skus = list(monitoreados)
    rng.shuffle(skus)
    grupos = [
        ("caro_vs_mercado", N_CARO, CARO_U),
        ("barato_vs_mercado", N_BARATO, BARATO_V),
        ("competidor_sin_stock", N_SIN_STOCK, None),
    ]
    plan, pos = {}, 0
    for tipo, n, rango in grupos:
        for sku in skus[pos:pos + n]:
            plan[sku] = {"tipo": tipo, "m": rng.uniform(*rango) if rango else None}
        pos += n
    return plan

def generar_competencia(monitoreados, precio_propio, fechas, idx_rel, plan, rng):
    """
    Un precio por (sku, fecha de relevamiento, competidor)
    Precio = precio propio vigente * (1 + g) con g acotado a TOPE_BRECHA_BASE
    En los escenarios, g se corre hacia la brecha objetivo en los ultimos relevamientos
    """
    filas = []
    for sku in monitoreados:
        propio = precio_propio[sku].to_numpy()
        esc = plan.get(sku)
        tipo = esc["tipo"] if esc else None
        trampa = rng.choice(COMPETIDORES) if tipo == "competidor_sin_stock" else None
        estado = {
            c: {"base": SESGO[c] + rng.uniform(-0.03, 0.03), "dev": 0.0,
                "ruido": rng.uniform(-RUIDO_ESC, RUIDO_ESC)}
            for c in COMPETIDORES
        }
        for k, i in enumerate(idx_rel):
            pos = len(idx_rel) - 1 - k
            rampa = RAMPA[pos] if pos < len(RAMPA) else 0.0
            disp = {c: rng.random() >= PROB_SIN_STOCK for c in COMPETIDORES}
            if not any(disp.values()):
                disp[COMPETIDORES[0]] = True
            if pos == 0:
                disp = {c: True for c in COMPETIDORES}
            for c in COMPETIDORES:
                st = estado[c]
                st["dev"] = acotar(0.6 * st["dev"] + rng.gauss(0, 0.012), -0.02, 0.02)
                g = acotar(st["base"] + st["dev"], -TOPE_BRECHA_BASE, TOPE_BRECHA_BASE)
                if tipo in ("caro_vs_mercado", "barato_vs_mercado") and rampa > 0:
                    signo = -1 if tipo == "caro_vs_mercado" else 1
                    objetivo = signo * (esc["m"] + st["ruido"])
                    g = g * (1 - rampa) + objetivo * rampa
                precio = redondear(propio[i] * (1 + g))
                disponible = disp[c]
                if trampa == c and pos == 0:
                    precio = redondear(propio[i] * (1 - rng.uniform(*TRAMPA_DESC)))
                    disponible = False
                filas.append((sku, fechas[i], c, precio, disponible))
    return pd.DataFrame(
        filas,  columns=["sku", "fecha", "competidor", "precio_competidor_final", "disponible"]
    )    

def brecha_final(comp, precio_propio, fechas):
    """Brecha del ultimo relevamiento: mediana de competidores CON stock y minimo de todos"""
    ult = comp[comp["fecha"] == fechas[-1]]
    mediana = ult[ult["disponible"]].groupby("sku")["precio_competidor_final"].median()
    minimo = ult.groupby("sku")["precio_competidor_final"].min()
    t = pd.DataFrame({"mediana_mercado": mediana, "minimo_mercado": minimo})
    t["precio_propio"] = precio_propio.iloc[-1][t.index].to_numpy()
    t["brecha_pct"] = t["precio_propio"] / t["mediana_mercado"] - 1
    t["brecha_min_pct"] = t["precio_propio"] / t["minimo_mercado"] - 1
    return t

def armar_escenarios(plan, brechas):
    """Tabla de verdad de referencia con la brecha realmente lograda"""
    filas = []
    for sku in sorted(plan):
        b = brechas.loc[sku]
        filas.append((
            sku, plan[sku]["tipo"], b["precio_propio"], round(b["mediana_mercado"], 2),
            round(b["brecha_pct"], 4), round(b["brecha_min_pct"], 4),
        ))
    return pd.DataFrame(filas, columns=[
        "sku", "tipo_escenario", "precio_propio", "mediana_mercado", "brecha_pct", "brecha_min_pct",
    ])

# --- ventas
def asignar_base_semanal(productos, precio_ini, rng):
    """Rotacion base por SKU: pocas clases A concentran el volumen; lo caro vende menos"""
    skus = productos["sku"].tolist()
    cat = productos.set_index("sku")["categoria"]
    claves = {s: rng.random() ** (1.0 / PESO_CLASE_A[cat[s]]) for s in skus}
    orden = sorted(skus, key=claves.get, reverse=True)
    n = len(skus)
    n_a, n_b = round(PCT_A * n), round(PCT_B * n)
    clase = {s: "A" for s in orden[:n_a]}
    resto = orden[n_a:]
    clase_b = set(rng.sample(resto, n_b))
    for s in resto:
        clase[s] = "B" if s in clase_b else "C"
    base = {}
    for s in skus:
        f_precio = acotar((precio_ini[s] / 5_000) ** -0.5, 0.15, 3.0)
        base[s] = rng.uniform(*BASE_SEMANAL[clase[s]]) * f_precio
    return base

def razon_precio_mercado(comp, precio_propio, fechas):
    """Precio propio / mediana de mercado (con stock), semana a semana, para los monitoreados"""
    disp = comp[comp["disponible"]]
    med = (disp.groupby(["fecha", "sku"])["precio_competidor_final"].median()
           .unstack("sku").reindex(fechas).bfill().ffill())
    razon = precio_propio[med.columns].to_numpy() / med.to_numpy()
    assert not np.isnan(razon).any(), "Rawszon precio/mercado con huecos"
    return pd.DataFrame(razon, index=fechas, columns=med.columns)

def generar_ventas(productos, precio_propio, comp, fechas, categorias, rng, rng_np):
    skus = productos["sku"].tolist()
    n, m = len(fechas), len(skus)
    cat = productos["categoria"].to_numpy()

    base = np.array([asignar_base_semanal(productos, precio_propio.iloc[0], rng)[s] for s in skus]) \
        if False else None
    base_dict = asignar_base_semanal(productos, precio_propio.iloc[0], rng)
    base = np.array([base_dict[s] for s in skus])

    # estacionalidad suave, con fase propia por categoria
    fase = {c: rng.uniform(0, 2 * math.pi) for c in sorted(categorias)}
    t = np.arange(n)
    estacion = np.column_stack([
        1 + (0.20 if c == "pinturas_y_accesorios" else 0.12) * np.sin(2 * np.pi * t / 52 + fase[c])
        for c in cat
    ])

    inactivo = np.where(productos["activo"].to_numpy(), 1.0, FACTOR_INACTIVO)

    #elasticidad: solo donde hay referencia de mercado (SKUs monitoreados)
    factor = np.ones((n, m))
    razon = razon_precio_mercado(comp, precio_propio, fechas)
    col = {s: j for j, s in enumerate(skus)}
    for s in razon.columns:
        factor[:, col[s]] = np.clip(razon[s].to_numpy() ** -ELASTICIDAD, *LIM_ELAST)

    lam = base[None, :] * estacion * inactivo[None, :] * factor
    unidades = rng_np.poisson(lam)

    precios = precio_propio[skus].to_numpy()
    descuento = np.where(rng_np.random((n, m)) < PROB_DESC, rng_np.uniform(0, MAX_DESC, (n, m)), 0.0)
    ingreso = np.round(unidades * precios * (1 - descuento), 2)

    ventas = pd.DataFrame({
        "sku": skus * n,
        "fecha": fechas.repeat(m),
        "unidades_vendidas": unidades.ravel(),
        "ingreso_total_final": ingreso.ravel(),
    })
    return ventas.sort_values(["sku", "fecha"]).reset_index(drop=True)


# --- validacion
def validar(productos, precio_propio, comp, ventas, esc, brechas, fechas, fechas_rel, umbral):
    skus = productos["sku"].tolist()
    mon = set(productos.loc[productos["monitoreado_competencia"], "sku"])

    # competencia: estructura y grano
    assert not comp.duplicated(["sku", "fecha", "competidor"]).any(), "Duplicados en competencia"
    assert set(comp["sku"]) == mon, "Competencia debe cubrir exactamente los monitoreados"
    assert set(comp["competidor"]) == set(COMPETIDORES), "Competidores inesperados"
    assert set(comp["fecha"]) == set(fechas_rel), "Fechas de relevamiento incorrectas"
    assert (comp["fecha"].dt.day_of_week == 0).all(), "Hay relevamientos que no son lunes"
    assert len(comp) == len(mon) * len(COMPETIDORES) * len(fechas_rel), "cantidad de filas inesperadas"
    assert (comp["precio_competidor_final"] > 0).all(), "Hay precios de competencia <= 0"
    assert comp["disponible"].dtype == bool, "disponible debe ser booleano"
    sin_stock = 1 - comp["disponible"].mean()
    assert 0.05 <= sin_stock <= 0.11, f"% sin stock fuera de rango: {sin_stock:.1%}"
    ult = comp[comp["fecha"] == fechas[-1]]
    assert ult[ult["disponible"]].groupby("sku").size().min() >= 2, "Menos de 2 competidores con stock"

    # escenarios y brechas
    assert len(esc) == N_CARO + N_BARATO + N_SIN_STOCK and esc["sku"].is_unique, "Escenarios mal definidos"
    caro = esc[esc["tipo_escenario"] == "caro_vs_mercado"]
    barato = esc[esc["tipo_escenario"] == "barato_vs_mercado"]
    trampa = esc[esc["tipo_escenario"] == "competidor_sin_stock"]
    assert len(caro) == N_CARO and (caro["brecha_pct"] >= umbral).all(), "Escenario caro sin brecha >= umbral"
    assert len(barato) == N_BARATO and (barato["brecha_pct"] <= -umbral).all(), "Escenario barato sin brecha <= -umbral"
    assert len(trampa) == N_SIN_STOCK, "Faltan escenarios sin stock"
    assert (trampa["brecha_pct"].abs() < umbral).all(), "Sin stock la brecha con disponibles supera el umbral"
    assert (trampa["brecha_min_pct"] >= umbral).all(), "Sin stock: el competidor sin stock no es una trampa"
    resto = brechas.drop(index=esc["sku"])
    assert len(resto) == len(mon) - len(esc), "Cantidad de SKUs normales inesperada"
    assert (resto["brecha_pct"].abs() < umbral).all(), "SKU no planteado con brecha >= umbral"

    # ventas estructura y grano
    assert not ventas.duplicated(["sku", "fecha"]).any(), "Duplicados en ventas"
    assert set(ventas["sku"]) == set(skus), "Ventas != productos.csv"
    assert set(ventas["fecha"]) == set(fechas), "Fechas de ventas != calendario"
    assert len(ventas) == len(skus) * len(fechas), "cantidad de filas de ventas inesperadas"
    assert pd.api.types.is_integer_dtype(ventas["unidades_vendidas"]), "Unidaddes deben ser enteras"
    assert (ventas["unidades_vendidas"] >= 0).all(), "Unidades negativas"
    assert (ventas["ingreso_total_final"] >= 0).all(), "Ingreso negativo"

    # ventas: ingreso coherente con unidades x precio vigente (descuento del 0-5%)
    u = ventas.pivot(index="fecha", columns="sku", values="unidades_vendidas").reindex(index=fechas, columns=skus)
    ing = ventas.pivot(index="fecha", columns="sku", values="ingreso_total_final").reindex(index=fechas, columns=skus)
    assert not u.isna().any().any() and not ing.isna().any().any(), "Ventas con huecos"
    uv, iv = u.to_numpy(), ing.to_numpy()
    pv = precio_propio.reindex(index=fechas, columns=skus).to_numpy()
    mask = uv > 0
    assert (iv[~mask] == 0).all(), "Ingreso con 0 unidades"
    ratio = iv[mask] / (uv[mask] * pv[mask])
    assert (ratio >= 1 - MAX_DESC - 0.0001).all() and (ratio <= 1.0001).all(), "Ingreso incoherente con el precio"

    # concentracion de la rotacion
    tot = ventas.groupby("sku")["unidades_vendidas"].sum().sort_values(ascending=False)
    conc = tot.iloc[:round(0.25 * len(tot))].sum() / tot.sum()
    assert MIN_CONC <= conc <= MAX_CONC, f"Concentracion del top 25%: {conc:.1%} (esperando {MIN_CONC:.0%}-{MAX_CONC:.0%})"

def main():
    rng = random.Random(SEED)
    rng_np = np.random.default_rng(SEED)
    umbral, categorias = cargar_config()

    productos = pd.read_csv(RUTA_PRODUCTOS)
    precios = pd.read_csv(RUTA_PRECIOS, parse_dates=["fecha"])
    fechas = pd.date_range(end=FECHA_FIN, periods=N_SEMANAS, freq="W-MON")

    assert set(productos["categoria"]) == categorias, "Categorias != YAML"
    assert set(PESO_CLASE_A) == categorias, "PESO_CLASE_A no coincide con el YAML"

    precio_propio = (precios.pivot(index="fecha", columns="sku", values="precio_venta_final")
                     .reindex(fechas).ffill())
    assert not precio_propio.isna().any().any(), "Serie de precios propios con huecos"
    assert set(precio_propio.columns) == set(productos["sku"]), "precios != productos.csv"

    n = len(fechas)
    idx_rel = list(range(n - 1, 0, -FRECUENCIA_RELEVAMIENTO))[::-1]
    fechas_rel = fechas[idx_rel]
    monitoreados = productos.loc[productos["monitoreado_competencia"], "sku"].tolist()

    plan = planear_escenarios(monitoreados, rng)
    comp = generar_competencia(monitoreados, precio_propio, fechas, idx_rel, plan, rng)
    brechas = brecha_final(comp, precio_propio, fechas)
    esc = armar_escenarios(plan, brechas)
    ventas = generar_ventas(productos, precio_propio, comp, fechas, categorias, rng, rng_np)

    validar(productos, precio_propio, comp, ventas, esc, brechas, fechas, fechas_rel, umbral)

    comp = comp.sort_values(["sku", "fecha", "competidor"])
    comp.to_csv(RUTA_COMP, index=False, date_format="%Y-%m-%d", float_format="%.2f")
    ventas.to_csv(RUTA_VENTAS, index=False, date_format="%Y-%m-%d", float_format="%.2f")
    esc.to_csv(RUTA_ESC, index=False)

    tot = ventas.groupby("sku")["unidades_vendidas"].sum().sort_values(ascending=False)
    print(f"OK: {len(comp)} filas de competencia -> {RUTA_COMP.relative_to(RAIZ)}")
    print(f"OK: {len(ventas)} filas de ventas -> {RUTA_VENTAS.relative_to(RAIZ)}")
    print(f"OK: {len(esc)} escenarios -> {RUTA_ESC.relative_to(RAIZ)}\n")
    print(f"Relevamientos sin stock: {1 - comp['disponible'].mean():.1%}")
    print(f"Top 25% de SKUs = {tot.iloc[:round(0.25 * len(tot))].sum() / tot.sum():.1%} de las unidades")
    print(f"Unidades por semana (media): {ventas.groupby('fecha')['unidades_vendidas'].sum().mean():,.0f}")
    print(f"Facturación semanal media (con IVA): ${ventas.groupby('fecha')['ingreso_total_final'].sum().mean():,.0f}\n")
    print("Brecha por escenario:\n",
          esc.groupby("tipo_escenario")[["brecha_pct", "brecha_min_pct"]].agg(["min", "max"]).round(3))


if __name__ == "__main__":
    main()
