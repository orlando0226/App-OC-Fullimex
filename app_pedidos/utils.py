from datetime import datetime
import re
import pandas as pd

def ahora_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def fmt_miles(valor, moneda: str = "") -> str:
    try:
        num = float(valor or 0)
        if num.is_integer():
            texto = f"{int(num):,}".replace(",", ".")
        else:
            decimales = 4 if moneda == "UF" else 2
            ent, dec = f"{num:,.{decimales}f}".split(".")
            ent = ent.replace(",", ".")
            dec = dec.rstrip("0")
            texto = f"{ent},{dec}" if dec else ent

        if moneda == "CLP":
            return f"${texto}"
        if moneda == "UF":
            return f"UF {texto}"
        return texto
    except (ValueError, TypeError):
        return "0"

def formatear_rut_chileno(rut_raw) -> str:
    if not rut_raw or pd.isna(rut_raw):
        return ""
    limpio = re.sub(r"[^0-9kK]", "", str(rut_raw)).upper()
    if len(limpio) < 2:
        return str(rut_raw).strip().upper()
    cuerpo, dv = limpio[:-1], limpio[-1]
    return f"{int(cuerpo):,}".replace(",", ".") + f"-{dv}"

def descomponer_referencia(texto_ref) -> tuple[str, str]:
    if not texto_ref or pd.isna(texto_ref):
        return "", ""
    texto = str(texto_ref).strip()
    oc_m = re.search(r"(?:OC|N_OC|Orden(?:\s+de\s+Compra)?)\s*[:#\-]?\s*([A-Za-z0-9\-]+)", texto, re.I)
    hes_m = re.search(r"(?:HES|Hoja\s+de\s+Entrada)\s*[:#\-]?\s*([A-Za-z0-9\-]+)", texto, re.I)
    oc = oc_m.group(1).strip() if oc_m else ""
    hes = hes_m.group(1).strip() if hes_m else ""
    if not oc and not hes and len(texto.split()) == 1:
        oc = texto
    return oc, hes

def recalcular_totales_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    for col in [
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
    ]:
        if col not in df.columns:
            df[col] = 0.0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    for idx, row in df.iterrows():
        mon = str(row.get("Moneda", "CLP")).strip().upper()
        dec = 4 if mon == "UF" else 0
        c_oc = float(row["Cantidad"])
        p_oc = float(row["Precio_Unitario"])
        df.at[idx, "Precio_Total_Linea"] = round(c_oc * p_oc, dec)

        c_fac = float(row["Cantidad_Facturar"])
        p_fac = float(row["Precio_Facturar"])
        df.at[idx, "Neto_Facturar_Linea"] = round(c_fac * p_fac, dec)

    for (cli, oc), grp in df.groupby(["Cliente", "N_OC"], sort=False):
        mon = str(grp.iloc[0].get("Moneda", "CLP")).strip().upper()
        dec = 4 if mon == "UF" else 0

        neto_oc = round(grp["Precio_Total_Linea"].sum(), dec)
        iva_oc = round(neto_oc * 0.19, dec)
        total_oc = round(neto_oc + iva_oc, dec)

        neto_fac = round(grp["Neto_Facturar_Linea"].sum(), dec)
        iva_fac = round(neto_fac * 0.19, dec)
        total_fac = round(neto_fac + iva_fac, dec)

        mask = (df["Cliente"] == cli) & (df["N_OC"] == oc)
        df.loc[mask, "Monto_Neto_Pedido"] = neto_oc
        df.loc[mask, "IVA_Pedido"] = iva_oc
        df.loc[mask, "Total_Pedido"] = total_oc

        df.loc[mask, "Monto_Neto_Facturar"] = neto_fac
        df.loc[mask, "IVA_Facturar"] = iva_fac
        df.loc[mask, "Total_Facturar"] = total_fac

    return df


def validar_unicidad_cliente_rut(df: pd.DataFrame, cliente_nuevo: str, rut_nuevo: str) -> list[str]:
    if df.empty:
        return []
    cli_norm = cliente_nuevo.strip().lower()
    rut_form = formatear_rut_chileno(rut_nuevo)
    errores = []
    for _, row in df[["Cliente", "RUT"]].drop_duplicates().iterrows():
        c_ex = str(row.get("Cliente", "")).strip()
        r_ex = formatear_rut_chileno(str(row.get("RUT", "")).strip())
        if not c_ex or not r_ex:
            continue
        if c_ex.lower() == cli_norm and r_ex != rut_form:
            errores.append(f"El cliente '{c_ex}' ya está registrado con el RUT {r_ex}.")
            break
        if r_ex == rut_form and c_ex.lower() != cli_norm:
            errores.append(f"El RUT {rut_form} ya pertenece al cliente '{c_ex}'.")
            break
    return errores

def oc_ya_existe(df: pd.DataFrame, cliente: str, oc: str) -> bool:
    if df.empty or not cliente.strip() or not oc.strip():
        return False
    c_up, o_up = cliente.strip().upper(), oc.strip().upper()
    mask = (df["Cliente"].str.strip().str.upper() == c_up) & (df["N_OC"].str.strip().str.upper() == o_up)
    return bool(mask.any())
