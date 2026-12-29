# Mi taller: administración para un taller de confección

App local en Python (Streamlit + SQLite + pandas).

## Funciones
- Registro diario de movimientos, con cobros y pagos pendientes.
- Importación de Excel/CSV con validación por fila y borrado por lote.
- Flujo de caja diario, semanal y mensual.
- Inventario con alertas de reposición y valorización.
- Catálogos editables y respaldo en Excel.

## Instalación
    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # macOS / Linux
    pip install -r requirements.txt

## Uso
    streamlit run app.py            # tus datos reales (data/negocio.db)
    streamlit run demo_app.py       # demo con datos ficticios (data/demo.db)
    python -m pytest                # pruebas

## Privacidad
`data/`, los Excel y los CSV están en `.gitignore`. No subas datos reales.

## Criterios
- Un movimiento pendiente no afecta la caja hasta marcarlo como pagado. No registres además un "cobro" o "pago" por el mismo dinero.
- Las ventas (`ingreso`) con producto restan stock; las compras lo suman.

## Hoja de ruta
Priorización, deudas, precio de venta, rentabilidad, metas, plan, caja fuerte, checklist, adelantos y cierres.
