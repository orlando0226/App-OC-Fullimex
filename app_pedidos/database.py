import json
import os
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
import gspread
import pandas as pd
from .config import COLS_NUMERICAS, COLUMNAS, HOJA_ORDENES
from .utils import formatear_rut_chileno

load_dotenv()

def _get_gspread_client():
    creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON")
    if not creds_json:
        raise ValueError("Falta GOOGLE_CREDENTIALS_JSON en .env o variables de entorno.")


    info = json.loads(creds_json)
    return gspread.service_account_from_dict(info)


# info = json.loads(creds_json)
    # scopes = [
    #     "https://googleapis.com",
    #     "https://googleapis.com",
    # ]

    # creds = Credentials.from_service_account_info(info, scopes=scopes)
    # return gspread.authorize(creds)


def cargar_hoja(nombre_hoja: str, cols_objetivo: list[str] = COLUMNAS) -> pd.DataFrame:
    sheet_id = os.getenv("GOOGLE_SHEET_ID_OC", "").strip()
    print(f"DEBUG SHEET_ID: [{sheet_id}] (len={len(sheet_id)})")

    try:
        gc = _get_gspread_client()
        ws = gc.open_by_key(sheet_id).worksheet(nombre_hoja)
        records = ws.get_all_records()
        df = pd.DataFrame(records)
    except Exception:
        return pd.DataFrame(columns=cols_objetivo)

    if df.empty:
        return pd.DataFrame(columns=cols_objetivo)

    df = df.dropna(how="all")
    for col in cols_objetivo:
        if col not in df.columns:
            df[col] = "CLP" if col == "Moneda" else (0.0 if col in COLS_NUMERICAS else "")
        elif col in COLS_NUMERICAS:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        else:
            df[col] = (
                df[col].fillna("").astype(str)
                .str.replace(r"\.0$", "", regex=True)
                .replace({"nan": "", "None": ""})
            )

    if "Moneda" in df.columns:
        df["Moneda"] = df["Moneda"].replace({"": "CLP"}).apply(lambda x: x if x in ["CLP", "UF"] else "CLP")
    if "RUT" in df.columns:
        df["RUT"] = df["RUT"].apply(formatear_rut_chileno)

    return df[cols_objetivo]

def cargar_ordenes() -> pd.DataFrame:
    return cargar_hoja(HOJA_ORDENES, COLUMNAS)

def guardar_hoja(nombre_hoja: str, df: pd.DataFrame, cols_objetivo: list[str]):
    sheet_id = os.getenv("GOOGLE_SHEET_ID_OC", "").strip()
    print(f"DEBUG SHEET_ID: [{sheet_id}] (len={len(sheet_id)})")

    gc = _get_gspread_client()
    ws = gc.open_by_key(sheet_id).worksheet(nombre_hoja)
    df_clean = df[cols_objetivo].fillna("")
    ws.clear()
    ws.update([df_clean.columns.values.tolist()] + df_clean.values.tolist())
