HOJA_ORDENES = "Ordenes de compra"
HOJA_FACTURAS = "Facturas"
HOJA_NC = "Notas de credito"

COLUMNAS = [
    "ID_Pedido", "N_OC", "HES", "Fecha", "RUT", "Cliente",
    "Lugar_Despacho", "Producto", "Descripcion", "Moneda",
    "Cantidad", "Precio_Unitario", "Precio_Total_Linea",
    "Monto_Neto_Pedido", "IVA_Pedido", "Total_Pedido",
    "Fase", "Nota_Credito_Ref",
]

COLUMNAS_FACTURAS = [c for c in COLUMNAS if c != "Nota_Credito_Ref"] + ["Factura"]
COLUMNAS_NC = COLUMNAS_FACTURAS + ["Nota de Credito"]

COLS_NUMERICAS = [
    "Cantidad", "Precio_Unitario", "Precio_Total_Linea",
    "Monto_Neto_Pedido", "IVA_Pedido", "Total_Pedido",
]
