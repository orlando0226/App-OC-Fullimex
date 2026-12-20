# ==============================================================================
# BLOQUE 1: IMPORTACIONES, ESTADO BASE Y CARGA INICIAL DE DATOS
# ==============================================================================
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


class PedidoState(rx.State):
    # Campos del formulario (Pestañas IA y Manual)
    fecha: str = date.today().isoformat()
    moneda: str = "CLP"
    cliente: str = ""
    rut: str = ""
    lugar_despacho: str = ""
    n_oc: str = ""
    hes: str = ""
    items: list[dict] = [{"producto": "", "descripcion": "", "cantidad": 1.0, "precio": 0.0}]

    # Listados para pestañas de gestión y notas de crédito
    ocs_pendientes: list[dict] = []
    facturas_activas: list[dict] = []
    cargando_ia: bool = False

    def cargar_todo(self):
        """Carga órdenes pendientes y facturas activas desde la base de datos."""
        df = cargar_ordenes()
        pend = df[(df["N_OC"].str.strip() != "") & (df["Fase"] == "Pendiente")]
        resumen = []
        for (cli, oc), grp in pend.groupby(["Cliente", "N_OC"], sort=False):
            primera = grp.iloc[0]
            resumen.append({
                "cliente": cli,
                "rut": primera["RUT"],
                "n_oc": oc,
                "fecha": primera["Fecha"],
                "despacho": primera["Lugar_Despacho"],
                "moneda": primera["Moneda"],
                "total_fmt": fmt_miles(grp["Total_Pedido"].sum(), primera["Moneda"]),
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
                "total_fmt": fmt_miles(grp["Total_Pedido"].sum(), primera["Moneda"]),
            })
        self.facturas_activas = res_fac

    # ==========================================================================
    # BLOQUE 2: GESTIÓN DE ÍTEMS DEL FORMULARIO Y CÁLCULO DE TOTALES EN VIVO
    # ==========================================================================
    def agregar_item(self):
        self.items.append({"producto": "", "descripcion": "", "cantidad": 1.0, "precio": 0.0})

    def quitar_item(self, index: int):
        if len(self.items) > 1:
            self.items.pop(index)

    def actualizar_item(self, index: int, campo: str, valor: str):
        if campo in ["cantidad", "precio"]:
            try:
                self.items[index][campo] = float(valor or 0)
            except ValueError:
                self.items[index][campo] = 0.0
        else:
            self.items[index][campo] = valor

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

    # ==========================================================================
    # BLOQUE 3: PROCESAMIENTO DE IMAGEN CON CLAUDE IA
    # ==========================================================================
    async def procesar_imagen_ia(self, files: list[rx.UploadFile]):
        if not files:
            yield rx.toast.warning("Selecciona o arrastra una imagen primero.")
            return

        self.cargando_ia = True
        yield

        try:
            file = files[0]
            data = await file.read()
            media_type = mimetypes.guess_type(file.filename)[0] or "image/png"
            extraidos = extraer_pedidos_con_claude(data, media_type)

            if extraidos:
                p = extraidos[0]
                self.fecha = str(p.get("fecha", ""))[:10] or date.today().isoformat()
                self.moneda = p.get("moneda", "CLP")
                self.cliente = p.get("cliente", "")
                self.rut = p.get("rut", "")
                self.lugar_despacho = p.get("lugar_despacho", "")
                self.n_oc = p.get("n_oc", "")
                self.hes = p.get("hes", "")
                self.items = [
                    {
                        "producto": it.get("producto", ""),
                        "descripcion": it.get("descripcion", ""),
                        "cantidad": float(it.get("cantidad", 1.0)),
                        "precio": float(it.get("precio_unitario", 0.0)),
                    }
                    for it in extraidos
                ]
                yield rx.toast.success("Datos extraídos con Claude correctamente.")
            else:
                yield rx.toast.warning("No se detectaron productos en la imagen.")
        except Exception as e:
            yield rx.toast.error(f"Error IA: {e}")
        finally:
            self.cargando_ia = False
    # ==========================================================================
    # BLOQUE 4: VALIDACIÓN Y GUARDADO DE PEDIDO COMPLETO
    # ==========================================================================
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

        # Limpiar formulario tras guardar
        self.cliente = ""
        self.rut = ""
        self.lugar_despacho = ""
        self.n_oc = ""
        self.hes = ""
        self.items = [{"producto": "", "descripcion": "", "cantidad": 1.0, "precio": 0.0}]
        self.cargar_todo()
        return rx.toast.success("Pedido guardado correctamente.")

    # ==========================================================================
    # BLOQUE 5: CAMBIO DE FASE A FACTURACIÓN, ELIMINACIÓN Y NOTAS DE CRÉDITO
    # ==========================================================================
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

