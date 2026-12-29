"""Reglas del negocio, sin interfaz (se pueden probar solas)."""
import math
from datetime import date, datetime
import pandas as pd

OBLIGATORIOS = ["fecha", "tipo", "monto", "categoria", "contraparte"]
OPCIONALES = ["nota", "metodo_pago", "producto", "cantidad", "trabajador", "fecha_vencimiento", "estado"]
PERMITIDAS = {"ingreso": {"ingreso"}, "cobro": {"ingreso"}, "gasto": {"gasto", "costo"},
              "compra": {"costo", "activo", "gasto"}, "pago": {"deuda", "costo", "gasto"}}
ENTRADAS = {"ingreso", "cobro"}

def texto(v):
    return "" if v is None or pd.isna(v) else str(v).strip()

def leer_fecha(v):
    if isinstance(v, (date, datetime)) and not pd.isna(v):
        return v.strftime("%Y-%m-%d")
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto(v), formato).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError("fecha inválida (usa AAAA-MM-DD)")

def numero(v, campo):
    try:
        n = float(v)
    except (TypeError, ValueError):
        n = math.nan
    if not math.isfinite(n) or n <= 0:
        raise ValueError(f"{campo} debe ser un número mayor que 0, con punto decimal")
    return n

def normalizar(df):
    return df.rename(columns=lambda c: str(c).strip().lower().replace("í", "i").replace("é", "e"))

def validar(df, categorias, productos, existentes):
    """Devuelve (filas válidas, errores, avisos). categorias es {nombre: tipo}."""
    df = normalizar(df)
    faltan = [c for c in OBLIGATORIOS if c not in df.columns]
    if faltan:
        return [], [f"Archivo rechazado. Faltan columnas: {', '.join(faltan)}"], []
    vistos = {(r.fecha, r.tipo, float(r.monto), r.contraparte) for r in existentes.itertuples()}
    filas, errores, avisos = [], [], []
    for n, r in enumerate(df.to_dict("records"), start=2):
        try:
            f = {c: texto(r.get(c)) or None for c in OBLIGATORIOS + OPCIONALES}
            vacios = [c for c in OBLIGATORIOS if f[c] is None]
            if vacios:
                raise ValueError(f"falta {', '.join(vacios)}")
            f["fecha"] = leer_fecha(r["fecha"])
            f["tipo"] = f["tipo"].lower()
            f["monto"] = numero(r["monto"], "monto")
            if f["tipo"] not in PERMITIDAS:
                raise ValueError("tipo no válido")
            if categorias.get(f["categoria"]) not in PERMITIDAS[f["tipo"]]:
                raise ValueError("categoría inexistente o no corresponde al tipo")
            if f["producto"]:
                if f["producto"] not in productos:
                    raise ValueError("producto no está en el catálogo")
                f["cantidad"] = numero(r.get("cantidad"), "cantidad")
            f["estado"] = (f["estado"] or "pagado").lower()
            if f["estado"] not in ("pagado", "pendiente"):
                raise ValueError("estado debe ser pagado o pendiente (un parcial va en dos filas)")
            if f["fecha_vencimiento"]:
                f["fecha_vencimiento"] = leer_fecha(r["fecha_vencimiento"])
            f["fecha_pago"] = f["fecha"] if f["estado"] == "pagado" else None
            clave = (f["fecha"], f["tipo"], f["monto"], f["contraparte"])
            if clave in vistos:
                avisos.append(f"Fila {n}: posible duplicado")
            vistos.add(clave)
            filas.append(f)
        except ValueError as e:
            errores.append(f"Fila {n}: {e}")
    return filas, errores, avisos

def flujo(mov):
    """Solo dinero que ya se movió, con signo y por fecha de pago."""
    m = mov[mov["estado"] == "pagado"].copy()
    es_entrada = m["tipo"].isin(ENTRADAS)
    m["entradas"] = m["monto"].where(es_entrada, 0.0)
    m["salidas"] = m["monto"].where(~es_entrada, 0.0)
    m["fecha_pago"] = pd.to_datetime(m["fecha_pago"])
    return m

def inventario(productos, mov):
    """Stock = inicial + compras - ventas; así deshacer un lote lo revierte."""
    p = productos.copy()
    signo = mov["tipo"].map({"compra": 1, "ingreso": -1}).fillna(0)
    cambio = (mov["cantidad"].fillna(0).astype(float) * signo).groupby(mov["producto"]).sum()
    num = ["costo", "stock_inicial", "stock_minimo", "stock_maximo"]
    p[num] = p[num].astype(float).fillna(0)
    p["stock"] = p["stock_inicial"] + p["nombre"].map(cambio).fillna(0)
    p["bajo_minimo"] = p["stock"] < p["stock_minimo"]
    p["comprar"] = (p["stock_maximo"] - p["stock"]).clip(lower=0).where(p["bajo_minimo"], 0)
    p["valor"] = p["stock"].clip(lower=0) * p["costo"]
    return p
