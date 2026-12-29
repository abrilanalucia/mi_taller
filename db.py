"""Acceso a SQLite."""
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS categorias(nombre TEXT PRIMARY KEY, tipo TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contrapartes(nombre TEXT PRIMARY KEY, rol TEXT NOT NULL, telefono TEXT);
CREATE TABLE IF NOT EXISTS productos(nombre TEXT PRIMARY KEY, tipo TEXT NOT NULL, unidad TEXT,
 costo REAL, precio_venta REAL, stock_inicial REAL, stock_minimo REAL, stock_maximo REAL);
CREATE TABLE IF NOT EXISTS trabajadores(nombre TEXT PRIMARY KEY, rol TEXT, pago_por_pieza REAL, sueldo_fijo REAL);
CREATE TABLE IF NOT EXISTS movimientos(id INTEGER PRIMARY KEY, fecha TEXT, tipo TEXT, monto REAL,
 categoria TEXT, contraparte TEXT, nota TEXT, metodo_pago TEXT, producto TEXT, cantidad REAL,
 trabajador TEXT, fecha_vencimiento TEXT, estado TEXT, fecha_pago TEXT, lote TEXT);
CREATE TABLE IF NOT EXISTS ajustes(clave TEXT PRIMARY KEY, valor REAL);
"""
CATEGORIAS = {
 "ingreso": "Ventas de prendas,Confección a medida,Arreglos,Adelantos de clientes,Venta de retazos,Otros ingresos",
 "costo": "Telas,Hilos y avíos,Moldes,Servicios externos,Mano de obra directa,Empaque y etiquetas,Mermas",
 "gasto": "Alquiler,Servicios,Mantenimiento,Repuestos y agujas,Transporte,Publicidad,Comisiones,Sueldos administrativos,Devoluciones,Gastos bancarios,Imprevistos",
 "activo": "Máquinas de coser,Remalladora/cortadora/plancha,Herramientas menores",
 "deuda": "Préstamos bancarios,Tela a crédito,Adelantos a proveedores,Cuotas de máquinas",
 "separación": "Ahorro máquina nueva,Fondo de emergencia,Impuestos,Reserva para deuda",
}

@contextmanager
def conectar(ruta):
    con = sqlite3.connect(ruta)
    try:
        with con:
            yield con
    finally:
        con.close()

def iniciar(ruta, demo=False):
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    nueva = not Path(ruta).exists()
    with conectar(ruta) as con:
        con.executescript(SCHEMA)
        if nueva:
            con.executemany("INSERT INTO categorias VALUES(?,?)",
                [(n, t) for t, ns in CATEGORIAS.items() for n in ns.split(",")])
            if demo:
                sembrar(con)

def sembrar(con):
    """Datos 100 % ficticios."""
    con.execute("INSERT INTO ajustes VALUES('saldo_inicial', 1500)")
    con.executemany("INSERT INTO contrapartes(nombre,rol) VALUES(?,?)",
        [("Cliente Demo", "cliente"), ("Textiles Ejemplo", "proveedor")])
    con.executemany("INSERT INTO productos VALUES(?,?,?,?,?,?,?,?)",
        [("Tela algodón", "insumo", "m", 12.5, None, 8, 10, 30),
         ("Polo blanco M", "producto", "unidad", 18.5, 26.5, 40, 10, 50)])
    for dias, tipo, monto, cat, quien, estado in [
        (20, "ingreso", 850, "Ventas de prendas", "Cliente Demo", "pagado"),
        (15, "compra", 250, "Telas", "Textiles Ejemplo", "pagado"),
        (8, "gasto", 600, "Alquiler", "varios", "pagado"),
        (3, "ingreso", 420, "Confección a medida", "Cliente Demo", "pendiente"),
        (1, "compra", 300, "Telas", "Textiles Ejemplo", "pendiente")]:
        f = (date.today() - timedelta(days=dias)).isoformat()
        con.execute("INSERT INTO movimientos(fecha,tipo,monto,categoria,contraparte,estado,fecha_pago,lote)"
            " VALUES(?,?,?,?,?,?,?,'demo')", (f, tipo, monto, cat, quien, estado, f if estado == "pagado" else None))

def leer(ruta, tabla):
    with conectar(ruta) as con:
        return pd.read_sql(f"SELECT * FROM {tabla}", con)

def ejecutar(ruta, sql, params=()):
    with conectar(ruta) as con:
        con.execute(sql, params)

def insertar(ruta, filas, lote):
    with conectar(ruta) as con:
        for f in filas:
            f = {**f, "lote": lote}
            con.execute(f"INSERT INTO movimientos({','.join(f)}) VALUES({','.join('?' * len(f))})", list(f.values()))

def reemplazar(ruta, tabla, df):
    """Guarda un catálogo completo; si algo falla no cambia nada."""
    with conectar(ruta) as con:
        con.execute(f"DELETE FROM {tabla}")
        df.to_sql(tabla, con, if_exists="append", index=False)
