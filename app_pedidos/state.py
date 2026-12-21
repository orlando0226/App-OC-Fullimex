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
            mon = primera["Moneda"]
            lineas = []
            for _, r in grp.iterrows():
                cant_val = float(r.get("Cantidad", 0) or 0)
                cant_str = str(int(cant_val)) if cant_val.is_integer() else str(cant_val)
                lineas.append({
                    "producto": str(r.get("Producto", "")),
                    "descripcion": str(r.get("Descripcion", "")),
                    "cantidad": cant_str,
                    "precio_fmt": fmt_miles(r.get("Precio_Unitario", 0), mon),
                    "subtotal_fmt": fmt_miles(r.get("Precio_Total_Linea", 0), mon),
                })

            resumen.append({
                "cliente": cli,
                "rut": primera["RUT"],
                "n_oc": oc,
                "hes": str(primera.get("HES", "")).strip() or "Sin HES",
                "fecha": primera["Fecha"],
                "despacho": primera["Lugar_Despacho"],
                "moneda": mon,
                "neto_fmt": fmt_miles(primera["Monto_Neto_Pedido"], mon),
                "iva_fmt": fmt_miles(primera["IVA_Pedido"], mon),
                "total_fmt": fmt_miles(primera["Total_Pedido"], mon),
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
