import base64
from datetime import date, datetime
import mimetypes
import pandas as pd
import reflex as rx
from .ai_service import extraer_pedidos_con_claude
from .config import COLUMNAS, COLUMNAS_FACTURAS, COLUMNAS_NC, HOJA_FACTURAS, HOJA_NC, HOJA_ORDENES
from .database import cargar_hoja, cargar_ordenes, guardar_hoja
from .utils import (
    ahora_str,
    fmt_miles,
    formatear_rut_chileno,
    oc_ya_existe,
    recalcular_totales_df,
    validar_unicidad_cliente_rut,
)

OPCION_NUEVO = "+ Nuevo..."

def _nuevo_item_vacio(moneda: str = "CLP") -> dict:
    return {
        "producto": "",
        "descripcion": "",
        "cantidad": 1.0,
        "precio": 0.0,
        "subtotal_fmt": fmt_miles(0, moneda),
        "descs_opciones": [OPCION_NUEVO],
    }

class PedidoState(rx.State):
    fecha: str = date.today().isoformat()
    moneda: str = "CLP"
    cliente: str = ""
    rut: str = ""
    lugar_despacho: str = ""
    n_oc: str = ""
    hes: str = ""
    items: list[dict] = [_nuevo_item_vacio("CLP")]

    mapa_cliente_rut: dict[str, str] = {}
    mapa_cliente_despachos: dict[str, list[str]] = {}
    mapa_producto_descripciones: dict[str, list[str]] = {}
    lista_clientes: list[str] = [OPCION_NUEVO]
    lista_productos: list[str] = [OPCION_NUEVO]

    cliente_sel: str = OPCION_NUEVO
    despacho_sel: str = OPCION_NUEVO

    ocs_pendientes: list[dict] = []
    facturas_activas: list[dict] = []
    cargando_ia: bool = False
    imagen_pegada_preview: str = ""

    @rx.var
    def despachos_disponibles(self) -> list[str]:
        if self.cliente_sel != OPCION_NUEVO and self.cliente_sel in self.mapa_cliente_despachos:
            desps = self.mapa_cliente_despachos[self.cliente_sel]
            return desps + [OPCION_NUEVO]
        return [OPCION_NUEVO]
    def cargar_todo(self):
        df = cargar_ordenes()

        c_rut: dict[str, str] = {}
        c_desp: dict[str, set[str]] = {}
        p_desc: dict[str, set[str]] = {}

        if not df.empty:
            for _, row in df.iterrows():
                cli = str(row.get("Cliente", "")).strip()
                rut_val = str(row.get("RUT", "")).strip()
                desp = str(row.get("Lugar_Despacho", "")).strip()
                prod = str(row.get("Producto", "")).strip()
                desc = str(row.get("Descripcion", "")).strip()

                if cli:
                    if rut_val and cli not in c_rut:
                        c_rut[cli] = rut_val
                    c_desp.setdefault(cli, set())
                    if desp:
                        c_desp[cli].add(desp)

                if prod:
                    p_desc.setdefault(prod, set())
                    if desc:
                        p_desc[prod].add(desc)

        self.mapa_cliente_rut = c_rut
        self.mapa_cliente_despachos = {k: sorted(list(v)) for k, v in c_desp.items()}
        self.mapa_producto_descripciones = {k: sorted(list(v)) for k, v in p_desc.items()}
        self.lista_clientes = sorted(list(c_rut.keys())) + [OPCION_NUEVO]
        self.lista_productos = sorted(list(p_desc.keys())) + [OPCION_NUEVO]

        pend = df[(df["N_OC"].str.strip() != "") & (df["Fase"] == "Pendiente")]
        resumen = []
        for (cli, oc), grp in pend.groupby(["Cliente", "N_OC"], sort=False):
            primera = grp.iloc[0]
            mon = str(primera["Moneda"]).strip().upper()
            dec = 4 if mon == "UF" else 0
            lineas = []
            neto_general = 0.0

            for _, r in grp.iterrows():
                prod_val = str(r.get("Producto", "")).strip()
                cant_val = float(r.get("Cantidad", 0) or 0)
                precio_val = float(r.get("Precio_Unitario", 0) or 0)
                neto_linea = round(cant_val * precio_val, dec)
                iva_linea = round(neto_linea * 0.19, dec)
                total_linea = round(neto_linea + iva_linea, dec)
                neto_general += neto_linea

                descs_prod = self.mapa_producto_descripciones.get(prod_val, [])
                lineas.append({
                    "producto": prod_val,
                    "descripcion": str(r.get("Descripcion", "")).strip(),
                    "cantidad": cant_val,
                    "precio": precio_val,
                    "neto_fmt": fmt_miles(neto_linea, mon),
                    "iva_fmt": fmt_miles(iva_linea, mon),
                    "total_fmt": fmt_miles(total_linea, mon),
                    "descs_opciones": descs_prod + [OPCION_NUEVO],
                })

            neto_general = round(neto_general, dec)
            iva_general = round(neto_general * 0.19, dec)
            total_general = round(neto_general + iva_general, dec)

            resumen.append({
                "cliente": cli,
                "rut": primera["RUT"],
                "n_oc": oc,
                "hes": str(primera.get("HES", "")).strip() or "Sin HES",
                "hes_raw": str(primera.get("HES", "")).strip(),
                "fecha": primera["Fecha"],
                "despacho": primera["Lugar_Despacho"],
                "moneda": mon,
                "neto_fmt": fmt_miles(neto_general, mon),
                "iva_fmt": fmt_miles(iva_general, mon),
                "total_fmt": fmt_miles(total_general, mon),
                "lineas": lineas,
            })
        self.ocs_pendientes = resumen

        df_fac = cargar_hoja(HOJA_FACTURAS, COLUMNAS_FACTURAS)
        facs = df_fac[df_fac["Fase"].str.strip() == "Facturado"]
        res_fac = []
        for (cli, oc, fac), grp in facs.groupby(["Cliente", "N_OC", "Factura"], sort=False):
            primera = grp.iloc[0]
            res_fac.append({
                "cliente": cli,
                "rut": primera["RUT"],
                "n_oc": oc,
                "factura": str(fac),
                "fecha": primera["Fecha"],
                "total_fmt": fmt_miles(primera["Total_Pedido"], primera["Moneda"]),
            })
        self.facturas_activas = res_fac
    def _recalcular_subtotales_items(self, lista_items: list[dict]) -> list[dict]:
        dec = 4 if self.moneda == "UF" else 0
        for it in lista_items:
            sub = round(float(it.get("cantidad", 0)) * float(it.get("precio", 0)), dec)
            it["subtotal_fmt"] = fmt_miles(sub, self.moneda)
        return lista_items

    def set_moneda_y_recalcular(self, valor: str):
        self.moneda = valor
        self.items = self._recalcular_subtotales_items([dict(it) for it in self.items])

    def seleccionar_cliente(self, valor: str):
        self.cliente_sel = valor
        if valor == OPCION_NUEVO:
            self.cliente = ""
            self.rut = ""
            self.despacho_sel = OPCION_NUEVO
            self.lugar_despacho = ""
        else:
            self.cliente = valor
            self.rut = self.mapa_cliente_rut.get(valor, "")
            desps = self.mapa_cliente_despachos.get(valor, [])
            if desps:
                self.despacho_sel = desps[0]
                self.lugar_despacho = desps[0]
            else:
                self.despacho_sel = OPCION_NUEVO
                self.lugar_despacho = ""

    def seleccionar_despacho(self, valor: str):
        self.despacho_sel = valor
        if valor == OPCION_NUEVO:
            self.lugar_despacho = ""
        else:
            self.lugar_despacho = valor

    def agregar_item(self):
        self.items = [*self.items, _nuevo_item_vacio(self.moneda)]

    def quitar_item(self, index: int):
        if len(self.items) > 1:
            self.items = [it for i, it in enumerate(self.items) if i != index]

    def seleccionar_producto_item(self, index: int, valor: str):
        nuevos_items = [dict(it) for it in self.items]
        if valor == OPCION_NUEVO:
            nuevos_items[index]["producto"] = ""
            nuevos_items[index]["descripcion"] = ""
            nuevos_items[index]["descs_opciones"] = [OPCION_NUEVO]
        else:
            nuevos_items[index]["producto"] = valor
            descs = self.mapa_producto_descripciones.get(valor, [])
            nuevos_items[index]["descripcion"] = descs[0] if descs else ""
            nuevos_items[index]["descs_opciones"] = descs + [OPCION_NUEVO]
        self.items = nuevos_items

    def seleccionar_descripcion_item(self, index: int, valor: str):
        nuevos_items = [dict(it) for it in self.items]
        if valor == OPCION_NUEVO:
            nuevos_items[index]["descripcion"] = ""
        else:
            nuevos_items[index]["descripcion"] = valor
        self.items = nuevos_items

    def actualizar_item(self, index: int, campo: str, valor: str):
        nuevos_items = [dict(it) for it in self.items]
        if campo in ["cantidad", "precio"]:
            try:
                nuevos_items[index][campo] = float(valor or 0)
            except ValueError:
                nuevos_items[index][campo] = 0.0
        else:
            nuevos_items[index][campo] = valor
        self.items = self._recalcular_subtotales_items(nuevos_items)

    @rx.var
    def resumen_totales(self) -> dict[str, str]:
        dec = 4 if self.moneda == "UF" else 0
        neto = round(sum(float(i["cantidad"]) * float(i["precio"]) for i in self.items), dec)
        iva = round(neto * 0.19, dec)
        total = round(neto + iva, dec)
        return {
            "neto": fmt_miles(neto, self.moneda),
            "iva": fmt_miles(iva, self.moneda),
            "total": fmt_miles(total, self.moneda),
        }
    def _recalcular_oc_pendiente(self, oc_dict: dict) -> dict:
        mon = str(oc_dict.get("moneda", "CLP")).strip().upper()
        dec = 4 if mon == "UF" else 0
        neto_general = 0.0
        nuevas_lineas = []
        for l in oc_dict["lineas"]:
            ld = dict(l)
            cant_val = float(ld.get("cantidad", 0) or 0)
            precio_val = float(ld.get("precio", 0) or 0)
            neto_linea = round(cant_val * precio_val, dec)
            iva_linea = round(neto_linea * 0.19, dec)
            total_linea = round(neto_linea + iva_linea, dec)
            neto_general += neto_linea
            ld["neto_fmt"] = fmt_miles(neto_linea, mon)
            ld["iva_fmt"] = fmt_miles(iva_linea, mon)
            ld["total_fmt"] = fmt_miles(total_linea, mon)
            nuevas_lineas.append(ld)

        neto_general = round(neto_general, dec)
        iva_general = round(neto_general * 0.19, dec)
        total_general = round(neto_general + iva_general, dec)
        oc_dict["lineas"] = nuevas_lineas
        oc_dict["neto_fmt"] = fmt_miles(neto_general, mon)
        oc_dict["iva_fmt"] = fmt_miles(iva_general, mon)
        oc_dict["total_fmt"] = fmt_miles(total_general, mon)
        return oc_dict

    def seleccionar_producto_pendiente(self, oc_idx: int, l_idx: int, valor: str):
        ocs = [dict(o) for o in self.ocs_pendientes]
        lineas = [dict(l) for l in ocs[oc_idx]["lineas"]]
        if valor == OPCION_NUEVO:
            lineas[l_idx]["producto"] = ""
            lineas[l_idx]["descripcion"] = ""
            lineas[l_idx]["descs_opciones"] = [OPCION_NUEVO]
        else:
            lineas[l_idx]["producto"] = valor
            descs = self.mapa_producto_descripciones.get(valor, [])
            lineas[l_idx]["descripcion"] = descs[0] if descs else ""
            lineas[l_idx]["descs_opciones"] = descs + [OPCION_NUEVO]
        ocs[oc_idx]["lineas"] = lineas
        self.ocs_pendientes = ocs

    def seleccionar_descripcion_pendiente(self, oc_idx: int, l_idx: int, valor: str):
        ocs = [dict(o) for o in self.ocs_pendientes]
        lineas = [dict(l) for l in ocs[oc_idx]["lineas"]]
        if valor == OPCION_NUEVO:
            lineas[l_idx]["descripcion"] = ""
        else:
            lineas[l_idx]["descripcion"] = valor
        ocs[oc_idx]["lineas"] = lineas
        self.ocs_pendientes = ocs

    def actualizar_linea_pendiente(self, oc_idx: int, l_idx: int, campo: str, valor: str):
        ocs = [dict(o) for o in self.ocs_pendientes]
        lineas = [dict(l) for l in ocs[oc_idx]["lineas"]]
        if campo in ["cantidad", "precio"]:
            try:
                lineas[l_idx][campo] = float(valor or 0)
            except ValueError:
                lineas[l_idx][campo] = 0.0
        else:
            lineas[l_idx][campo] = valor
        ocs[oc_idx]["lineas"] = lineas
        ocs[oc_idx] = self._recalcular_oc_pendiente(ocs[oc_idx])
        self.ocs_pendientes = ocs

    def agregar_linea_pendiente(self, oc_idx: int):
        ocs = [dict(o) for o in self.ocs_pendientes]
        mon = str(ocs[oc_idx].get("moneda", "CLP")).strip().upper()
        ocs[oc_idx]["lineas"] = [
            *ocs[oc_idx]["lineas"],
            {
                "producto": "",
                "descripcion": "",
                "cantidad": 1.0,
                "precio": 0.0,
                "neto_fmt": fmt_miles(0, mon),
                "iva_fmt": fmt_miles(0, mon),
                "total_fmt": fmt_miles(0, mon),
                "descs_opciones": [OPCION_NUEVO],
            },
        ]
        self.ocs_pendientes = ocs

    def quitar_linea_pendiente(self, oc_idx: int, l_idx: int):
        ocs = [dict(o) for o in self.ocs_pendientes]
        if len(ocs[oc_idx]["lineas"]) > 1:
            ocs[oc_idx]["lineas"] = [l for i, l in enumerate(ocs[oc_idx]["lineas"]) if i != l_idx]
            ocs[oc_idx] = self._recalcular_oc_pendiente(ocs[oc_idx])
            self.ocs_pendientes = ocs
    def guardar_edicion_oc(self, oc_idx: int):
        oc = self.ocs_pendientes[oc_idx]
        validas = [l for l in oc["lineas"] if str(l["producto"]).strip() and float(l["cantidad"]) > 0]
        if not validas:
            return rx.toast.error("La OC debe tener al menos un producto con cantidad mayor a 0.")

        df_actual = cargar_ordenes()
        mask = (
            (df_actual["Cliente"].str.strip() == str(oc["cliente"]).strip())
            & (df_actual["N_OC"].str.strip() == str(oc["n_oc"]).strip())
            & (df_actual["Fase"].str.strip() == "Pendiente")
        )
        df_resto = df_actual[~mask].copy()

        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        nuevas = []
        for idx, l in enumerate(validas):
            nuevas.append({
                "ID_Pedido": f"PED-{ts}-{idx}",
                "N_OC": str(oc["n_oc"]).strip(),
                "HES": str(oc.get("hes_raw", "")).strip(),
                "Fecha": str(oc["fecha"]).strip(),
                "RUT": str(oc["rut"]).strip(),
                "Cliente": str(oc["cliente"]).strip(),
                "Lugar_Despacho": str(oc["despacho"]).strip(),
                "Producto": str(l["producto"]).strip(),
                "Descripcion": str(l["descripcion"]).strip(),
                "Moneda": str(oc["moneda"]).strip(),
                "Cantidad": float(l["cantidad"]),
                "Precio_Unitario": float(l["precio"]),
                "Precio_Total_Linea": 0.0,
                "Monto_Neto_Pedido": 0.0,
                "IVA_Pedido": 0.0,
                "Total_Pedido": 0.0,
                "Fase": "Pendiente",
                "Nota_Credito_Ref": "",
            })

        df_nuevas = recalcular_totales_df(pd.DataFrame(nuevas))
        df_final = pd.concat([df_resto, df_nuevas], ignore_index=True)
        guardar_hoja(HOJA_ORDENES, df_final, COLUMNAS)
        self.cargar_todo()
        return rx.toast.success(f"Cambios guardados en OC {oc['n_oc']}.")

    def cancelar_edicion_oc(self):
        self.cargar_todo()
        return rx.toast.info("Edición cancelada. Datos restaurados.")

    def _cargar_resultado_ia(self, extraidos: list[dict]):
        p = extraidos[0]
        self.fecha = str(p.get("fecha", ""))[:10] or date.today().isoformat()
        self.moneda = p.get("moneda", "CLP")
        cli_ia = p.get("cliente", "").strip()
        desp_ia = p.get("lugar_despacho", "").strip()

        self.cliente = cli_ia
        self.cliente_sel = cli_ia if cli_ia in self.mapa_cliente_rut else OPCION_NUEVO
        self.rut = p.get("rut", "") or self.mapa_cliente_rut.get(cli_ia, "")

        self.lugar_despacho = desp_ia
        desps_cli = self.mapa_cliente_despachos.get(cli_ia, [])
        self.despacho_sel = desp_ia if desp_ia in desps_cli else OPCION_NUEVO

        self.n_oc = p.get("n_oc", "")
        self.hes = p.get("hes", "")
        nuevos_items = []
        for it in extraidos:
            prod_ia = it.get("producto", "").strip()
            descs = self.mapa_producto_descripciones.get(prod_ia, [])
            nuevos_items.append({
                "producto": prod_ia,
                "descripcion": it.get("descripcion", ""),
                "cantidad": float(it.get("cantidad", 1.0)),
                "precio": float(it.get("precio_unitario", 0.0)),
                "subtotal_fmt": "",
                "descs_opciones": descs + [OPCION_NUEVO],
            })
        self.items = self._recalcular_subtotales_items(nuevos_items)

    async def procesar_paste_ia(self, data_url: str):
        if not data_url or not data_url.startswith("data:image"):
            return

        self.imagen_pegada_preview = data_url
        self.cargando_ia = True
        yield

        try:
            header, b64_data = data_url.split(",", 1)
            media_type = header.split(";")[0].replace("data:", "") or "image/png"
            raw_bytes = base64.b64decode(b64_data)

            extraidos = extraer_pedidos_con_claude(raw_bytes, media_type)
            if extraidos:
                self._cargar_resultado_ia(extraidos)
                yield rx.toast.success("Captura pegada y procesada con Claude correctamente.")
            else:
                yield rx.toast.warning("No se detectaron productos en la captura.")
        except Exception as e:
            yield rx.toast.error(f"Error al procesar captura: {e}")
        finally:
            self.cargando_ia = False
    def guardar_pedido(self):
        df_actual = cargar_ordenes()
        rut_fmt = formatear_rut_chileno(self.rut)

        if not self.cliente.strip() or "-" not in rut_fmt or not self.lugar_despacho.strip() or not self.n_oc.strip():
            return rx.toast.error("Completa Cliente, RUT válido, Lugar de Despacho y N° OC.")

        if oc_ya_existe(df_actual, self.cliente, self.n_oc):
            return rx.toast.error(f"La OC {self.n_oc} ya existe para {self.cliente}.")

        errs_rut = validar_unicidad_cliente_rut(df_actual, self.cliente, rut_fmt)
        if errs_rut:
            return rx.toast.error(errs_rut[0])

        validos = [i for i in self.items if i["producto"].strip() and float(i["cantidad"]) > 0]
        if not validos:
            return rx.toast.error("Agrega al menos un producto con cantidad mayor a 0.")

        ahora = datetime.now()
        ts = ahora.strftime("%Y%m%d%H%M%S")
        nuevas = []

        for idx, it in enumerate(validos):
            nuevas.append({
                "ID_Pedido": f"PED-{ts}-{idx}",
                "N_OC": self.n_oc.strip(),
                "HES": self.hes.strip(),
                "Fecha": f"{self.fecha} {ahora.strftime('%H:%M:%S')}",
                "RUT": rut_fmt,
                "Cliente": self.cliente.strip(),
                "Lugar_Despacho": self.lugar_despacho.strip(),
                "Producto": it["producto"].strip(),
                "Descripcion": it["descripcion"].strip(),
                "Moneda": self.moneda,
                "Cantidad": float(it["cantidad"]),
                "Precio_Unitario": float(it["precio"]),
                "Precio_Total_Linea": 0.0,
                "Monto_Neto_Pedido": 0.0,
                "IVA_Pedido": 0.0,
                "Total_Pedido": 0.0,
                "Fase": "Pendiente",
                "Nota_Credito_Ref": "",
            })

        df_nuevas = recalcular_totales_df(pd.DataFrame(nuevas))
        df_final = pd.concat([df_actual, df_nuevas], ignore_index=True)
        guardar_hoja(HOJA_ORDENES, df_final, COLUMNAS)

        self.cliente = ""
        self.cliente_sel = OPCION_NUEVO
        self.rut = ""
        self.lugar_despacho = ""
        self.despacho_sel = OPCION_NUEVO
        self.n_oc = ""
        self.hes = ""
        self.imagen_pegada_preview = ""
        self.items = [_nuevo_item_vacio(self.moneda)]
        self.cargar_todo()
        return rx.toast.success("Pedido guardado correctamente.")

    def enviar_a_facturacion(self, cliente: str, n_oc: str):
        df = cargar_ordenes()
        mask = (df["Cliente"] == cliente) & (df["N_OC"] == n_oc) & (df["Fase"] == "Pendiente")
        df.loc[mask, "Fase"] = "Facturacion"
        guardar_hoja(HOJA_ORDENES, df, COLUMNAS)
        self.cargar_todo()
        return rx.toast.success(f"OC {n_oc} enviada a Facturación.")

    def eliminar_oc(self, cliente: str, n_oc: str):
        df = cargar_ordenes()
        df = df[~((df["Cliente"] == cliente) & (df["N_OC"] == n_oc) & (df["Fase"] == "Pendiente"))]
        guardar_hoja(HOJA_ORDENES, df, COLUMNAS)
        self.cargar_todo()
        return rx.toast.info(f"OC {n_oc} eliminada.")

    def emitir_nota_credito(self, cliente: str, n_oc: str, factura: str):
        df_fac = cargar_hoja(HOJA_FACTURAS, COLUMNAS_FACTURAS)
        cond = (
            (df_fac["Cliente"].str.strip() == cliente.strip())
            & (df_fac["N_OC"].str.strip() == n_oc.strip())
            & (df_fac["Factura"].astype(str).str.strip() == str(factura).strip())
            & (df_fac["Fase"].str.strip() == "Facturado")
        )
        df_target = df_fac[cond].copy()
        if df_target.empty:
            return rx.toast.warning("Esta factura ya no está en estado Facturado.")

        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        fecha_nc = ahora_str()
        filas_nc = []

        for idx, r in df_target.iterrows():
            filas_nc.append({
                "ID_Pedido": f"NC-{ts}-{idx}",
                "N_OC": str(r["N_OC"]).strip(),
                "HES": str(r["HES"]).strip(),
                "Fecha": fecha_nc,
                "RUT": formatear_rut_chileno(str(r["RUT"])),
                "Cliente": str(r["Cliente"]).strip(),
                "Lugar_Despacho": str(r["Lugar_Despacho"]).strip(),
                "Producto": str(r["Producto"]).strip(),
                "Descripcion": str(r["Descripcion"]).strip(),
                "Moneda": str(r["Moneda"]).strip(),
                "Cantidad": -abs(float(r["Cantidad"])),
                "Precio_Unitario": float(r["Precio_Unitario"]),
                "Precio_Total_Linea": -abs(float(r["Precio_Total_Linea"])),
                "Monto_Neto_Pedido": -abs(float(r["Monto_Neto_Pedido"])),
                "IVA_Pedido": -abs(float(r["IVA_Pedido"])),
                "Total_Pedido": -abs(float(r["Total_Pedido"])),
                "Fase": "Nota de Credito",
                "Factura": str(r["Factura"]).strip(),
                "Nota de Credito": "",
            })

        df_nc_new = pd.DataFrame(filas_nc, columns=COLUMNAS_NC)
        df_nc_old = cargar_hoja(HOJA_NC, COLUMNAS_NC)
        df_nc_final = df_nc_new if df_nc_old.empty else pd.concat([df_nc_old, df_nc_new], ignore_index=True)
        guardar_hoja(HOJA_NC, df_nc_final, COLUMNAS_NC)

        df_fac.loc[cond, "Fase"] = "Nota de Credito"
        guardar_hoja(HOJA_FACTURAS, df_fac, COLUMNAS_FACTURAS)

        df_ord = cargar_ordenes()
        mask_ord = (df_ord["Cliente"].str.strip() == cliente.strip()) & (df_ord["N_OC"].str.strip() == n_oc.strip())
        if mask_ord.any():
            df_ord.loc[mask_ord, "Fase"] = "Nota de Credito"
            guardar_hoja(HOJA_ORDENES, df_ord, COLUMNAS)

        self.cargar_todo()
        return rx.toast.success(f"Nota de Crédito emitida para OC {n_oc}.")
