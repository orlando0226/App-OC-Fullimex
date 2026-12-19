import base64
from datetime import datetime
import json
import os
import anthropic
from dotenv import load_dotenv
from .utils import ahora_str, descomponer_referencia, formatear_rut_chileno

load_dotenv()

def extraer_pedidos_con_claude(imagen_bytes: bytes, media_type: str) -> list[dict]:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("Falta configurar ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic(api_key=api_key)
    img_b64 = base64.standard_b64encode(imagen_bytes).decode("utf-8")

    prompt = (
        "Analiza esta captura de pantalla de una orden de compra, mensaje o pedido comercial. "
        "Extrae todos los productos solicitados y devuelve ÚNICAMENTE un arreglo JSON válido "
        "(sin texto adicional ni bloques markdown), con esta estructura exacta por cada ítem:\n"
        '[{"fecha": "YYYY-MM-DD HH:MM:SS", "cliente": "Nombre cliente", "rut": "RUT o vacío", '
        '"lugar_despacho": "Dirección o sucursal o vacío", '
        '"producto": "Nombre producto", "descripcion": "Detalle o especificación o vacío", '
        '"referencia": "Texto con OC y/o HES si aparece o vacío", '
        '"moneda": "CLP o UF", "cantidad": 0.0, "precio_unitario": 0.0}]'
    )

    respuesta = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": media_type, "data": img_b64},
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
    )

    texto = respuesta.content[0].text.strip()
    if texto.startswith("```"):
        texto = "\n".join(texto.splitlines()[1:-1]).strip()

    items = json.loads(texto)
    hora_actual = datetime.now().strftime("%H:%M:%S")
    for item in items:
        oc, hes = descomponer_referencia(item.get("referencia", ""))
        item["n_oc"] = oc
        item["hes"] = hes
        f_raw = str(item.get("fecha", "")).strip()
        item["fecha"] = f"{f_raw} {hora_actual}" if len(f_raw) == 10 else (f_raw or ahora_str())
        item["rut"] = formatear_rut_chileno(item.get("rut", ""))
        mon = str(item.get("moneda", "CLP")).strip().upper()
        item["moneda"] = mon if mon in ["CLP", "UF"] else "CLP"
        item["cantidad"] = float(item.get("cantidad", 0) or 0)
        item["precio_unitario"] = float(item.get("precio_unitario", 0) or 0)

    return items
