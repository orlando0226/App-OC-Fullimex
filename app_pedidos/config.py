import os
import json

SHEET_ID = os.getenv("SHEET_ID", "18cX-Q5C0z5-hN3mO1pZ2qR4sT6uV8wX0yZ1aB2cD3eF")
HOJA_ORDENES = os.getenv("HOJA_ORDENES", "Ordenes")
HOJA_FACTURAS = os.getenv("HOJA_FACTURAS", "Facturas")
HOJA_NC = os.getenv("HOJA_NC", "Notas_Credito")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GCP_SERVICE_ACCOUNT_JSON = os.getenv("GCP_SERVICE_ACCOUNT_JSON", "")

COLS_NUMERICAS = [
    "Cantidad",
    "Precio_Unitario",
    "Precio_Total_Linea",
    "Monto_Neto_Pedido",
    "IVA_Pedido",
    "Total_Pedido",
    "Cantidad_Facturar",
    "Precio_Facturar",
    "Neto_Facturar_Linea",
    "Monto_Neto_Facturar",
    "IVA_Facturar",
    "Total_Facturar",
]

COLUMNAS = [
    "ID_Pedido",
    "N_OC",
    "HES",
    "Fecha",
    "RUT",
    "Cliente",
    "Lugar_Despacho",
    "Producto",
    "Descripcion",
    "Moneda",
    "Cantidad",
    "Precio_Unitario",
    "Precio_Total_Linea",
    "Monto_Neto_Pedido",
    "IVA_Pedido",
    "Total_Pedido",
    "Cantidad_Facturar",
    "Precio_Facturar",
    "Neto_Facturar_Linea",
    "Monto_Neto_Facturar",
    "IVA_Facturar",
    "Total_Facturar",
    "Fase",
    "Nota_Credito_Ref",
]

COLUMNAS_FACTURAS = [
    "ID_Pedido",
    "N_OC",
    "HES",
    "Fecha",
    "RUT",
    "Cliente",
    "Lugar_Despacho",
    "Producto",
    "Descripcion",
    "Moneda",
    "Cantidad",
    "Precio_Unitario",
    "Precio_Total_Linea",
    "Monto_Neto_Pedido",
    "IVA_Pedido",
    "Total_Pedido",
    "Cantidad_Facturar",
    "Precio_Facturar",
    "Neto_Facturar_Linea",
    "Monto_Neto_Facturar",
    "IVA_Facturar",
    "Total_Facturar",
    "Fase",
    "Factura",
]

COLUMNAS_NC = [
    "ID_Pedido",
    "N_OC",
    "HES",
    "Fecha",
    "RUT",
    "Cliente",
    "Lugar_Despacho",
    "Producto",
    "Descripcion",
    "Moneda",
    "Cantidad",
    "Precio_Unitario",
    "Precio_Total_Linea",
    "Monto_Neto_Pedido",
    "IVA_Pedido",
    "Total_Pedido",
    "Cantidad_Facturar",
    "Precio_Facturar",
    "Neto_Facturar_Linea",
    "Monto_Neto_Facturar",
    "IVA_Facturar",
    "Total_Facturar",
    "Fase",
    "Factura",
    "Nota de Credito",
]
