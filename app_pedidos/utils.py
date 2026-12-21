from datetime import datetime
import re
import pandas as pd


def ahora_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt_miles(valor, moneda: str = "CLP") -> str:
    try:
        v = float(valor or 0)
    except (ValueError, TypeError):
        v = 0.0

    mon = str(moneda).strip().upper()
    if mon == "UF":
        txt = f"{v:,.4f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"UF {txt}"
    txt = f"{round(v):,}".replace(",", ".")
    return f"${txt}"


def formatear_rut_chileno(rut: str) -> str:
    limpio = "".join(c for c in str(rut).upper() if c.isalnum())
    if len(limpio) < 2:
        return str(rut).strip()
    cuerpo, dv = limpio[:-1], limpio[-1]
    try:
        cuerpo_fmt = f"{int(cuerpo):,}".replace(",", ".")
    except ValueError:
        cuerpo_fmt = cuerpo
    return f"{cuerpo_fmt}-{dv}"


def descomponer_referencia(texto: str) -> tuple[str, str]:
    txt = str(texto or "").strip()
    if not txt:
        return "", ""
    m_hes = re.search(r"(?:HES|H\.E\.S\.)[\s:#-]*([A-Za-z0-9-]+)", txt, re.IGNORECASE)
    m_oc = re.search(r"(?:OC|O\.C\.|ORDEN)[\s:#-]*([A-Za-z0-9-]+)", txt, re.IGNORECASE)
    hes = m_hes.group(1).strip() if m_hes else ""
    oc = m_oc.group(1).strip() if m_oc else txt
    return oc, hes


def oc_ya_existe(df: pd.DataFrame, cliente: str, n_oc: str) -> bool:
    if df.empty:
        return False
    c_norm = str(cliente).strip().lower()
    oc_norm = str(n_oc).strip().lower()
    mask = (df["Cliente"].astype(str).str.strip().str.lower() == c_norm) & (
        df["N_OC"].astype(str).str.strip().str.lower() == oc_norm
    )
    return bool(mask.any())


def validar_unicidad_cliente_rut(df: pd.DataFrame, cliente: str, rut_fmt: str) -> list[str]:
    if df.empty:
        return []
    errores = []
    c_norm = str(cliente).strip().lower()
    r_norm = str(rut_fmt).strip().upper()

    m_cli = df[df["Cliente"].astype(str).str.strip().str.lower() == c_norm]
    if not m_cli.empty:
        ruts_existentes = set(m_cli["RUT"].astype(str).str.strip().str.upper()) - {"", "NAN", "NONE"}
        if ruts_existentes and r_norm not in ruts_existentes:
            errores.append(f"El cliente '{cliente}' ya está registrado con otro RUT ({next(iter(ruts_existentes))}).")

    m_rut = df[df["RUT"].astype(str).str.strip().str.upper() == r_norm]
    if not m_rut.empty:
        clis_existentes = set(m_rut["Cliente"].astype(str).str.strip().str.lower()) - {"", "nan", "none"}
        if clis_existentes and c_norm not in clis_existentes:
            nombre_orig = m_rut.iloc[0]["Cliente"]
            errores.append(f"El RUT {rut_fmt} ya pertenece a otro cliente ('{nombre_orig}').")

    return errores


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
