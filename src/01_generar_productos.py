import random
from pathlib import Path
import pandas as pd
import yaml

# --- parametros
SEED = 42
N_MONITOREADOS = 40
PCT_DISCONTINUADOS = 0.05

RAIZ = Path(__file__).resolve().parent.parent
RUTA_YAML = RAIZ / "config" / "parametros.yml"
RUTA_SALIDA = RAIZ / "data" / "raw" / "productos.csv"

PROVEEDORES = [ # Ficticios
    "Distribuidora Del Sur",
    "Mayorista Ferrero SRL",
    "Herrajes Avellaneda Distribuciones",
    "Mayorista Norte Hogar",
    "Distribuidora Pampa Industrial",
]

UNIDADES_VALIDAS = {
    "unidad", "caja", "paquete", "metro", "kg",
    "rollo", "lata", "balde", "cartucho", "litro",
}

# --- configuracion
# tipos: (nombre, medidas, unidad_medida, alta comparacion)
# alta_comparacion=True -> el cliente lo compara de memoria; candidate a monitoreo.

CATALOGO = {
    "tornilleria_y_fijaciones": {
        "prefijo": "TOR", "cantidad": 50,
        "marcas": ["Fischer", "Hilti", "Bremen", "Fixar", "Tornifer"],
        "tipos": [
            ("Tornillo Autoperforante", ["6x1", "8x1 1/2", "10x2", "12x2 1/2"], "caja", False),
            ("Tornillo para Madera", ["4x40mm", "5x50mm", "6x70mm", "8x100mm"], "caja", False),
            ("Tornillo Hexagonal", ["1/4x1", "5/16x1 1/2", "3/8x2"], "caja", False),
            ("Bulón con Tuerca", ["M8x50", "M10x70", "M12x80"], "paquete", False),
            ("Arandela Plana", ["M6", "M8", "M10", "M12"], "paquete", False),
            ("Tuerca Hexagonal", ["M6", "M8", "M10", "M12"], "paquete", False),
            ("Tarugo de Nylon", ["6mm", "8mm", "10mm"], "paquete", True),
            ("Clavo de Acero", ["1 1/2 pulg", "2 pulg", "3 pulg"], "kg", False),
        ],
    },
    "herramientas_manuales": {
        "prefijo": "HMA", "cantidad": 30,
        "marcas": ["Stanley", "Tramontina", "Bahco", "Crossmaster", "Truper"],
        "tipos": [
            ("Martillo Carpintero", ["16 oz", "20 oz", "24 oz"], "unidad", False),
            ("Destornillador Phillips", ["PH1", "PH2", "PH3"], "unidad", False),
            ("Destornillador Plano", ["3x75mm", "5x100mm", "6x150mm"], "unidad", False),
            ("Pinza Universal", ["7 pulg", "8 pulg"], "unidad", False),
            ("Llave Combinada", ["10mm", "13mm", "17mm", "19mm"], "unidad", False),
            ("Llave Ajustable", ["8 pulg", "10 pulg", "12 pulg"], "unidad", False),
            ("Cinta Métrica", ["5m", "8m", "10m"], "unidad", True),
            ("Serrucho", ["16 pulg", "20 pulg"], "unidad", False),
            ("Nivel de Aluminio", ["40cm", "60cm", "120cm"], "unidad", False),
        ],
    },
    "herramientas_electricas": {
        "prefijo": "HEL", "cantidad": 25,
        "marcas": ["Bosch", "Makita", "Dewalt", "Black+Decker", "Gamma", "Skil"],
        "tipos": [
            ("Taladro Percutor", ["13mm 550W", "13mm 750W", "13mm 850W"], "unidad", False),
            ("Amoladora Angular", ["115mm 710W", "115mm 850W", "180mm 2000W"], "unidad", False),
            ("Atornillador Inalámbrico", ["12V", "18V"], "unidad", False),
            ("Sierra Circular", ["7 1/4 pulg 1500W", "7 1/4 pulg 1800W"], "unidad", False),
            ("Lijadora Orbital", ["200W", "250W"], "unidad", False),
            ("Mecha Widia", ["6mm", "8mm", "10mm", "12mm"], "unidad", True),
            ("Disco de Corte", ["115x1.0mm", "115x1.6mm", "180x1.6mm", "230x2.0mm"], "unidad", True),
            ("Disco de Desbaste", ["115x6mm", "180x6mm", "230x6mm"], "unidad", False),
        ],
    },
    "pinturas_y_accesorios": {
        "prefijo": "PIN", "cantidad": 30,
        "marcas": ["Alba", "Sherwin Williams", "Tersuave", "Plavicon", "Sinteplast"],
        "tipos": [
            ("Látex Interior Blanco", ["4L", "10L", "20L"], "balde", True),
            ("Látex Exterior", ["4L", "10L", "20L"], "balde", False),
            ("Esmalte Sintético Brillante", ["0.5L", "1L", "4L"], "lata", False),
            ("Barniz Marino", ["1L", "4L"], "lata", False),
            ("Rodillo de Lana", ["9cm", "22cm"], "unidad", False),
            ("Pincel de Cerda", ["1 pulg", "2 pulg", "3 pulg", "4 pulg"], "unidad", False),
            ("Cinta de Enmascarar", ["18mm x 40m", "24mm x 40m", "48mm x 40m"], "rollo", True),
            ("Aguarrás", ["1L", "5L"], "litro", False),
        ],
    },
    "sanitaria_y_plomeria": {
        "prefijo": "SAN", "cantidad": 25,
        "marcas": ["FV", "Ferrum", "Hidro 3", "Tigre", "Aqua System"],
        "tipos": [
            ("Canilla Mezcladora Cocina", ["Pico Alto", "Pico Bajo"], "unidad", False),
            ("Flexible de Conexión", ["30cm", "40cm", "50cm"], "unidad", False),
            ("Codo PVC", ["40mm", "50mm", "110mm"], "unidad", False),
            ("Caño PVC Cloacal", ["40mm x 3m", "50mm x 3m", "110mm x 4m"], "unidad", False),
            ("Cinta Teflón", ["12mm x 10m", "19mm x 10m"], "rollo", True),
            ("Sifón Doble", ["40mm", "50mm"], "unidad", False),
            ("Llave de Paso", ["1/2 pulg", "3/4 pulg"], "unidad", False),
            ("Tanque de Agua", ["500L", "1000L"], "unidad", False),
            ("Manguera Reforzada", ["1/2 pulg", "3/4 pulg"], "metro", False),
        ],
    },
    "electricidad_e_iluminacion": {
        "prefijo": "ELE", "cantidad": 25,
        "marcas": ["Philips", "Sica", "Cambre", "Schneider Electric", "Osram", "Kalop"],
        "tipos": [
            ("Cable Unipolar", ["1.5mm", "2.5mm", "4mm"], "metro", True),
            ("Cable Taller", ["2x1mm", "2x1.5mm", "3x1.5mm"], "metro", False),
            ("Lámpara LED", ["9W", "12W", "15W"], "unidad", True),
            ("Tira LED", ["5m 12V", "5m 24V"], "rollo", False),
            ("Tomacorriente Doble", ["10A", "20A"], "unidad", False),
            ("Llave Térmica", ["16A", "20A", "32A"], "unidad", False),
            ("Interruptor Diferencial", ["25A 30mA", "40A 30mA"], "unidad", False),
            ("Cinta Aisladora", ["10m", "20m"], "rollo", True),
            ("Zapatilla 5 Tomas", ["1.5m", "3m"], "unidad", False),
        ],
    },
    "adhesivos_y_selladores": {
        "prefijo": "ADH", "cantidad": 15,
        "marcas": ["Sika", "Loctite", "Poxipol", "Akapol", "Fischer"],
        "tipos": [
            ("Silicona Neutra", ["280ml Transparente", "280ml Blanca"], "cartucho", True),
            ("Silicona Acética", ["280ml Transparente", "280ml Blanca", "280ml Negra"], "cartucho", True),
            ("Adhesivo de Contacto", ["125cc", "250cc", "1L"], "lata", False),
            ("Adhesivo Epoxi Bicomponente", ["10ml", "25ml"], "unidad", False),
            ("Pegamento Instantáneo", ["2g", "3g"], "unidad", False),
            ("Sellador Poliuretánico", ["300ml", "600ml"], "cartucho", False),
            ("Espuma de Poliuretano", ["300ml", "500ml"], "lata", False),
        ],
    },
}

# --- funciones
def asignar_proveedores(rng):
    """Cada marca tiene un unico proveedor; reparto parejo entre los 5."""
    marcas = sorted({m for c in CATALOGO.values() for m in c["marcas"]})
    rng.shuffle(marcas)
    return {marca: PROVEEDORES[i % len(PROVEEDORES)] for i, marca in enumerate(marcas)}

def seleccionar_combinaciones(cfg, rng):
    """Toma combinaciones unicas (tipo, medida, marca) rotando entre tipos"""
    por_tipo = []
    for tipo, medidas, unidad, alta in cfg["tipos"]:
        combos = [(tipo, med, marca, unidad, alta) for med in medidas for marca in cfg["marcas"]]
        rng.shuffle(combos)
        por_tipo.append(combos)

    elegidos = []
    while len(elegidos) < cfg["cantidad"]:
        agrego = False
        for combos in por_tipo:
            if combos and len(elegidos) < cfg["cantidad"]:
                elegidos.append(combos.pop())
                agrego = True
        if not agrego:
            raise ValueError(f"Combinaciones insuficientes para {cfg['prefijo']}")
    return elegidos

def generar_catalogo(rng):
    prov_por_marca = asignar_proveedores(rng)
    filas = []
    for categoria, cfg in CATALOGO.items():
        for n, (tipo, medida, marca, unidad, alta) in enumerate(
            seleccionar_combinaciones(cfg, rng), start=1
        ):
            filas.append({
                "sku": f"{cfg['prefijo']}-{n:04d}",
                "nombre": f"{tipo} {medida} {marca}",
                "categoria": categoria,
                "marca": marca,
                "proveedor": prov_por_marca[marca],
                "unidad_medida": unidad,
                "activo": True,
                "monitoreado_competencia": False,
                "_alta_comparacion": alta, 
            })
    df = pd.DataFrame(filas)

    # 5% discontinuados
    n_inactivos = round(len(df) * PCT_DISCONTINUADOS)
    df.loc[rng.sample(list(df.index), n_inactivos), "activo"] = False

    # 40 monitoreados: primero alta comparacion activos, luego se completa
    pool = list(df.index[df["activo"] & df["_alta_comparacion"]])
    resto = list(df.index[df["activo"] & ~df["_alta_comparacion"]])
    if len(pool) >= N_MONITOREADOS:
        elegidos = rng.sample(pool, N_MONITOREADOS)
    else:
        elegidos = pool + rng.sample(resto, N_MONITOREADOS - len(pool))
    df.loc[elegidos, "monitoreado_competencia"] = True

    return df.drop(columns="_alta_comparacion")

def validar(df):
    with open(RUTA_YAML, encoding="utf-8")as f:
        cats_yaml = set(yaml.safe_load(f)["margenes_por_categoria"].keys())

    assert df["sku"].is_unique, "SKUs duplicados"
    assert df["nombre"].str.lower().is_unique, "Nombres repetidos"
    assert set(df["categoria"]) == cats_yaml, (
        f"Categorias no coinciden con YAML: {set(df['categoria']) ^ cats_yaml}"
    )
    for cat, cfg in CATALOGO.items():
        sub = df[df["categoria"] == cat]
        assert len(sub) == cfg["cantidad"], f"Cantidad incorrecta en {cat}"
        assert 4 <= sub["marca"].nunique() <= 6, f"Marcas fuera de rango en {cat}"
    assert set(df["proveedor"]) <= set(PROVEEDORES), "Proveedor desconocido"
    assert set(df["unidad_medida"]) <= UNIDADES_VALIDAS, "Unidad de medida invalida"
    assert df["monitoreado_competencia"].sum() == N_MONITOREADOS, "Monitoreados != 40"
    assert df.loc[df["monitoreado_competencia"], "activo"].all(), "Monitoreado inactivo"
    assert (~df["activo"]).sum() == round(len(df) * PCT_DISCONTINUADOS), "Inactivos != 5%"
    assert not df.isna().any().any(), "Hay nulos"

def main():
    rng = random.Random(SEED)
    df = generar_catalogo(rng)
    validar(df)

    RUTA_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(RUTA_SALIDA, index=False, encoding="utf-8")

    pd.set_option("display.width", 200, "display.max_columns", None)
    print(f"OK: {len(df)} SKUs -> {RUTA_SALIDA.relative_to(RAIZ)}\n")
    print(df.head(10), "\n")
    print(df["categoria"].value_counts(), "\n")
    print("activo:\n", df["activo"].value_counts(), "\n")
    print("monitoreado_competencia:\n", df["monitoreado_competencia"].value_counts())

if __name__ == "__main__":
    main()