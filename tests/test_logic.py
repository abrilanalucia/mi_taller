import pandas as pd
import logic

CATS = {"Telas": "costo"}
VACIO = pd.DataFrame(columns=["fecha", "tipo", "monto", "contraparte"])
BASE = {"fecha": "2026-12-20", "tipo": "compra", "monto": "150", "categoria": "Telas", "contraparte": "varios"}

def test_valida_y_rechaza():
    ok, errores, _ = logic.validar(pd.DataFrame([BASE, {**BASE, "monto": "abc"}]), CATS, set(), VACIO)
    assert len(ok) == 1 and len(errores) == 1

def test_stock_sube_con_compra():
    prod = pd.DataFrame([{"nombre": "Tela", "costo": 10, "stock_inicial": 8, "stock_minimo": 10, "stock_maximo": 30}])
    mov = pd.DataFrame([{"producto": "Tela", "cantidad": 5, "tipo": "compra"}])
    assert logic.inventario(prod, mov).stock.iloc[0] == 13
