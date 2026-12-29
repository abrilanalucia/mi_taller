import io, os, uuid
from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st
import db, logic

DEMO = os.getenv("DEMO") == "1"
RUTA = str(Path(__file__).parent / "data" / ("demo.db" if DEMO else "negocio.db"))
st.set_page_config(page_title="Mi taller", page_icon="🧵", layout="wide")
db.iniciar(RUTA, DEMO)

def tablas():
    cat = db.leer(RUTA, "categorias")
    return (dict(zip(cat.nombre, cat.tipo)), db.leer(RUTA, "productos"), db.leer(RUTA, "movimientos"))

def excel(hojas):
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as w:
        for nombre, df in hojas.items():
            df.to_excel(w, sheet_name=nombre, index=False)
    return salida.getvalue()

def saldo_inicial():
    a = db.leer(RUTA, "ajustes")
    return float(a.valor.iloc[0]) if len(a) else 0.0

def inicio():
    _, prod, mov = tablas()
    f = logic.flujo(mov)
    saldo = saldo_inicial() + f.entradas.sum() - f.salidas.sum()
    pend = mov[mov.estado == "pendiente"]
    entra = pend.tipo.isin(logic.ENTRADAS)
    a, b, c = st.columns(3)
    a.metric("Caja disponible", f"S/ {saldo:,.2f}")
    b.metric("Por cobrar", f"S/ {pend[entra].monto.sum():,.2f}")
    c.metric("Por pagar", f"S/ {pend[~entra].monto.sum():,.2f}")
    st.subheader("Pendientes")
    if pend.empty:
        st.info("No hay cobros ni pagos pendientes.")
    else:
        st.dataframe(pend[["id", "fecha", "fecha_vencimiento", "tipo", "monto", "contraparte"]], hide_index=True)
        i = st.selectbox("Número de movimiento", pend.id)
        if st.button("Marcar como pagado"):
            db.ejecutar(RUTA, "UPDATE movimientos SET estado='pagado', fecha_pago=? WHERE id=?",
                        (date.today().isoformat(), int(i)))
            st.rerun()
    bajos = logic.inventario(prod, mov).query("bajo_minimo")
    if len(bajos):
        st.warning("Reponer: " + ", ".join(bajos.nombre))

def registrar():
    cats, prod, mov = tablas()
    tipo = st.radio("Tipo", list(logic.PERMITIDAS), horizontal=True)
    with st.form("nuevo", clear_on_submit=False):
        fila = {"tipo": tipo, "fecha": st.date_input("Fecha"),
                "monto": st.number_input("Monto (S/)", min_value=0.0, step=1.0),
                "categoria": st.selectbox("Categoría", [n for n, t in cats.items() if t in logic.PERMITIDAS[tipo]]),
                "contraparte": st.selectbox("Cliente o proveedor", ["varios", *db.leer(RUTA, "contrapartes").nombre]),
                "estado": st.selectbox("Estado", ["pagado", "pendiente"]),
                "fecha_vencimiento": st.date_input("Vence (si está pendiente)", value=None),
                "metodo_pago": st.selectbox("Método", ["efectivo", "Yape", "transferencia", "crédito"]),
                "producto": st.selectbox("Producto o insumo", ["", *prod.nombre]),
                "cantidad": st.number_input("Cantidad", min_value=0.0),
                "trabajador": st.selectbox("Trabajador", ["", *db.leer(RUTA, "trabajadores").nombre]),
                "nota": st.text_input("Nota")}
        if st.form_submit_button("Guardar movimiento", type="primary"):
            ok, errores, avisos = logic.validar(pd.DataFrame([fila]), cats, set(prod.nombre), mov)
            if errores:
                st.error(errores[0].split(": ", 1)[1])
            else:
                db.insertar(RUTA, ok, "manual")
                st.success("Movimiento guardado.")
                if avisos:
                    st.warning("Ya existía uno igual. Revisa que no esté duplicado.")

def importar():
    cats, prod, mov = tablas()
    columnas = logic.OBLIGATORIOS + logic.OPCIONALES
    st.download_button("Descargar plantilla", excel({"Transacciones": pd.DataFrame(columns=columnas)}), "plantilla.xlsx")
    archivo = st.file_uploader("Excel o CSV", type=["xlsx", "csv"])
    if archivo:
        try:
            df = (pd.read_csv(archivo, sep=None, engine="python", dtype=str)
                  if archivo.name.lower().endswith(".csv") else pd.read_excel(archivo))
        except Exception as e:
            st.error(f"No se pudo leer el archivo: {e}")
        else:
            ok, errores, avisos = logic.validar(df, cats, set(prod.nombre), mov)
            st.write(f"{len(ok)} filas listas, {len(errores)} con error, {len(avisos)} avisos.")
            for e in errores:
                st.error(e)
            for a in avisos:
                st.warning(a)
            st.dataframe(pd.DataFrame(ok), hide_index=True)
            if ok and st.button(f"Importar {len(ok)} filas válidas", type="primary"):
                lote = f"LOTE-{date.today()}-{uuid.uuid4().hex[:4]}"
                db.insertar(RUTA, ok, lote)
                st.success(f"Importado como {lote}.")
                mov = db.leer(RUTA, "movimientos")
    st.subheader("Deshacer una importación")
    lotes = sorted(set(mov.lote) - {"manual", "demo"})
    if lotes:
        lote = st.selectbox("Lote", lotes)
        if st.checkbox(f"Confirmo borrar todo el lote {lote}") and st.button("Borrar lote"):
            db.ejecutar(RUTA, "DELETE FROM movimientos WHERE lote=?", (lote,))
            st.rerun()
    else:
        st.caption("Aún no hay importaciones.")

def caja():
    f = logic.flujo(tablas()[2])
    vista = st.radio("Vista", ["Diaria", "Semanal", "Mensual"], horizontal=True, index=2)
    if f.empty:
        st.info("Registra un movimiento pagado para ver tu flujo de caja.")
        return
    f["periodo"] = f.fecha_pago.dt.to_period({"Diaria": "D", "Semanal": "W", "Mensual": "M"}[vista]).astype(str)
    g = f.groupby("periodo")[["entradas", "salidas"]].sum()
    st.bar_chart(g, stack=False, color=["#2E7D6B", "#C2476B"])
    st.dataframe(g.assign(saldo=g.entradas - g.salidas))
    p = st.selectbox("Detalle por categoría", g.index[::-1])
    st.dataframe(f[f.periodo == p].groupby("categoria")[["entradas", "salidas"]].sum())

def inventario():
    _, prod, mov = tablas()
    inv = logic.inventario(prod, mov)
    st.metric("Valor del inventario (al costo)", f"S/ {inv.valor.sum():,.2f}")
    st.dataframe(inv[["nombre", "unidad", "stock", "stock_minimo", "bajo_minimo", "comprar", "valor"]], hide_index=True)

def catalogos():
    nuevo = st.number_input("Saldo inicial de caja (S/)", value=saldo_inicial())
    if st.button("Guardar saldo inicial"):
        db.ejecutar(RUTA, "INSERT OR REPLACE INTO ajustes VALUES('saldo_inicial',?)", (nuevo,))
        st.success("Saldo guardado.")
    tabla = st.selectbox("Lista", ["categorias", "contrapartes", "productos", "trabajadores"])
    opciones = {"categorias": ("tipo", list(db.CATEGORIAS)),
                "contrapartes": ("rol", ["cliente", "proveedor", "ambos"]),
                "productos": ("tipo", ["producto", "insumo", "herramienta"])}
    config = {c: st.column_config.NumberColumn(min_value=0.0) for c in
              ["costo", "precio_venta", "stock_inicial", "stock_minimo", "stock_maximo", "pago_por_pieza", "sueldo_fijo"]}
    config["nombre"] = st.column_config.TextColumn(required=True)
    if tabla in opciones:
        col, valores = opciones[tabla]
        config[col] = st.column_config.SelectboxColumn(options=valores, required=True)
    editado = st.data_editor(db.leer(RUTA, tabla), num_rows="dynamic", hide_index=True, column_config=config, key=tabla)
    if st.button("Guardar lista", type="primary"):
        try:
            db.reemplazar(RUTA, tabla, editado.dropna(subset=["nombre"]))
            st.success("Lista guardada.")
        except Exception:
            st.error("No se guardó. Revisa nombres repetidos o campos obligatorios vacíos.")

def respaldo():
    nombres = ["movimientos", "categorias", "contrapartes", "productos", "trabajadores", "ajustes"]
    st.download_button("Descargar respaldo en Excel", excel({n: db.leer(RUTA, n) for n in nombres}),
                       f"respaldo-{date.today()}.xlsx")

paginas = [st.Page(f, title=t) for f, t in [(inicio, "Inicio"), (registrar, "Nuevo movimiento"),
    (importar, "Importar"), (caja, "Flujo de caja"), (inventario, "Inventario"),
    (catalogos, "Catálogos"), (respaldo, "Respaldo")]]
pagina = st.navigation(paginas)
st.title(pagina.title)
if DEMO:
    st.caption("Versión demo con datos ficticios.")
pagina.run()
