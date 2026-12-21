from typing import Any
import reflex as rx
from .state import OPCION_NUEVO, PedidoState

def _fila_item(item: dict[str, Any], idx: int) -> rx.Component:
    prod_str = item["producto"].to(str)
    desc_str = item["descripcion"].to(str)
    descs_opciones = item["descs_opciones"].to(list[str])

    return rx.hstack(
        rx.vstack(
            rx.select(
                PedidoState.lista_productos,
                value=rx.cond(PedidoState.lista_productos.contains(prod_str), prod_str, OPCION_NUEVO),
                on_change=lambda v: PedidoState.seleccionar_producto_item(idx, v),
                width="100%",
            ),
            rx.cond(
                PedidoState.lista_productos.contains(prod_str),
                rx.fragment(),
                rx.input(
                    placeholder="Nuevo producto *",
                    value=prod_str,
                    on_change=lambda v: PedidoState.actualizar_item(idx, "producto", v),
                    width="100%",
                ),
            ),
            width="18%",
            spacing="1",
        ),
        rx.vstack(
            rx.select(
                descs_opciones,
                value=rx.cond(descs_opciones.contains(desc_str), desc_str, OPCION_NUEVO),
                on_change=lambda v: PedidoState.seleccionar_descripcion_item(idx, v),
                width="100%",
            ),
            rx.cond(
                descs_opciones.contains(desc_str),
                rx.fragment(),
                rx.input(
                    placeholder="Nueva descripción",
                    value=desc_str,
                    on_change=lambda v: PedidoState.actualizar_item(idx, "descripcion", v),
                    width="100%",
                ),
            ),
            width="20%",
            spacing="1",
        ),
        rx.input(
            type="number",
            placeholder="Cant. OC",
            value=item["cantidad"].to(str),
            on_change=lambda v: PedidoState.actualizar_item(idx, "cantidad", v),
            width="8%",
        ),
        rx.input(
            type="number",
            placeholder="Precio OC",
            value=item["precio"].to(str),
            on_change=lambda v: PedidoState.actualizar_item(idx, "precio", v),
            width="10%",
        ),
        rx.input(
            value=item["subtotal_oc_fmt"].to(str),
            read_only=True,
            variant="soft",
            width="11%",
        ),
        rx.input(
            type="number",
            placeholder="Cant. Fact.",
            value=item["cantidad_fac"].to(str),
            on_change=lambda v: PedidoState.actualizar_item(idx, "cantidad_fac", v),
            width="8%",
        ),
        rx.input(
            type="number",
            placeholder="Precio Fact.",
            value=item["precio_fac"].to(str),
            on_change=lambda v: PedidoState.actualizar_item(idx, "precio_fac", v),
            width="10%",
        ),
        rx.input(
            value=item["subtotal_fac_fmt"].to(str),
            read_only=True,
            variant="soft",
            color_scheme="green",
            width="11%",
        ),
        rx.button(
            "X",
            color_scheme="red",
            variant="soft",
            on_click=lambda: PedidoState.quitar_item(idx),
            width="4%",
        ),
        width="100%",
        spacing="1",
        align="start",
    )
def _formulario_pedido() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.input(type="date", value=PedidoState.fecha, on_change=PedidoState.set_fecha, width="25%"),
            rx.select(["CLP", "UF"], value=PedidoState.moneda, on_change=PedidoState.set_moneda_y_recalcular, width="20%"),
            rx.input(placeholder="N° OC *", value=PedidoState.n_oc, on_change=PedidoState.set_n_oc, width="27%"),
            rx.input(placeholder="HES (opcional)", value=PedidoState.hes, on_change=PedidoState.set_hes, width="28%"),
            width="100%",
            spacing="2",
        ),
        rx.hstack(
            rx.vstack(
                rx.select(
                    PedidoState.lista_clientes,
                    value=PedidoState.cliente_sel,
                    on_change=PedidoState.seleccionar_cliente,
                    width="100%",
                ),
                rx.cond(
                    PedidoState.cliente_sel == OPCION_NUEVO,
                    rx.input(
                        placeholder="Nombre nuevo cliente *",
                        value=PedidoState.cliente,
                        on_change=PedidoState.set_cliente,
                        width="100%",
                    ),
                ),
                width="40%",
                spacing="1",
            ),
            rx.input(
                placeholder="RUT (ej: 76.123.456-7) *",
                value=PedidoState.rut,
                on_change=PedidoState.set_rut,
                read_only=PedidoState.cliente_sel != OPCION_NUEVO,
                width="25%",
            ),
            rx.vstack(
                rx.select(
                    PedidoState.despachos_disponibles,
                    value=PedidoState.despacho_sel,
                    on_change=PedidoState.seleccionar_despacho,
                    width="100%",
                ),
                rx.cond(
                    PedidoState.despacho_sel == OPCION_NUEVO,
                    rx.input(
                        placeholder="Nuevo lugar de despacho *",
                        value=PedidoState.lugar_despacho,
                        on_change=PedidoState.set_lugar_despacho,
                        width="100%",
                    ),
                ),
                width="35%",
                spacing="1",
            ),
            width="100%",
            spacing="2",
            align="start",
        ),
        rx.divider(),
        rx.text("Productos del Pedido", weight="bold"),
        rx.hstack(
            rx.text("Producto", size="1", weight="bold", color="gray", width="18%"),
            rx.text("Descripción", size="1", weight="bold", color="gray", width="20%"),
            rx.text("Cant. OC", size="1", weight="bold", color="gray", width="8%"),
            rx.text("Precio OC", size="1", weight="bold", color="gray", width="10%"),
            rx.text("Total OC", size="1", weight="bold", color="gray", width="11%"),
            rx.text("Cant. Fact.", size="1", weight="bold", color="green", width="8%"),
            rx.text("Precio Fact.", size="1", weight="bold", color="green", width="10%"),
            rx.text("Total Fact.", size="1", weight="bold", color="green", width="11%"),
            rx.box(width="4%"),
            width="100%",
            spacing="1",
        ),
        rx.foreach(PedidoState.items, lambda item, idx: _fila_item(item, idx)),
        rx.button("+ Agregar Producto", variant="outline", on_click=PedidoState.agregar_item),
        rx.divider(),
        rx.hstack(
            rx.vstack(
                rx.text("Total Orden de Compra", weight="bold", size="2"),
                rx.hstack(
                    rx.badge(f"Neto OC: {PedidoState.resumen_totales['neto_oc']}", size="2"),
                    rx.badge(f"IVA OC: {PedidoState.resumen_totales['iva_oc']}", size="2"),
                    rx.badge(f"Total OC: {PedidoState.resumen_totales['total_oc']}", color_scheme="blue", size="2"),
                    spacing="2",
                ),
                align="start",
            ),
            rx.spacer(),
            rx.vstack(
                rx.text("Total a Facturar", weight="bold", size="2", color="green"),
                rx.hstack(
                    rx.badge(f"Neto Fact.: {PedidoState.resumen_totales['neto_fac']}", color_scheme="green", variant="soft", size="2"),
                    rx.badge(f"IVA Fact.: {PedidoState.resumen_totales['iva_fac']}", color_scheme="green", variant="soft", size="2"),
                    rx.badge(f"Total Fact.: {PedidoState.resumen_totales['total_fac']}", color_scheme="green", size="2"),
                    spacing="2",
                ),
                align="start",
            ),
            width="100%",
        ),
        rx.button("Guardar Pedido", color_scheme="blue", size="3", on_click=PedidoState.guardar_pedido),
        width="100%",
        spacing="3",
    )
def _tab_ia() -> rx.Component:
    script_paste = rx.script(
        """
        document.addEventListener('paste', function(e) {
            const items = (e.clipboardData || window.clipboardData).items;
            for (let i = 0; i < items.length; i++) {
                if (items[i].type.indexOf('image') !== -1) {
                    const blob = items[i].getAsFile();
                    const reader = new FileReader();
                    reader.onload = function(event) {
                        const input = document.getElementById('hidden_paste_input');
                        if (input) {
                            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                            nativeSetter.call(input, event.target.result);
                            input.dispatchEvent(new Event('input', { bubbles: true }));
                        }
                    };
                    reader.readAsDataURL(blob);
                }
            }
        });
        """
    )

    return rx.vstack(
        script_paste,
        rx.input(
            id="hidden_paste_input",
            on_change=PedidoState.procesar_paste_ia,
            display="none",
        ),
        rx.box(
            rx.vstack(
                rx.text("Pega tu captura de pantalla aquí (Ctrl + V / Cmd + V)", weight="bold", size="3"),
                rx.text(
                    "Saca un screenshot del correo o de la OC y presiona Ctrl+V en cualquier parte de esta pantalla.",
                    size="2",
                    color="gray",
                ),
                rx.cond(
                    PedidoState.cargando_ia,
                    rx.hstack(
                        rx.spinner(size="2"),
                        rx.text("Analizando captura con Claude IA...", color="blue", weight="medium"),
                        spacing="2",
                    ),
                ),
                rx.cond(
                    PedidoState.imagen_pegada_preview != "",
                    rx.image(
                        src=PedidoState.imagen_pegada_preview,
                        max_height="180px",
                        border_radius="8px",
                        border="1px solid #ddd",
                    ),
                ),
                align="center",
                spacing="2",
            ),
            border="2px dashed #3b82f6",
            background_color="#f8fafc",
            border_radius="10px",
            padding="2em",
            width="100%",
        ),
        rx.divider(),
        _formulario_pedido(),
        width="100%",
        spacing="4",
    )

def _fila_detalle_oc(oc_idx: int, linea: dict[str, Any], l_idx: int) -> rx.Component:
    prod_str = linea["producto"].to(str)
    desc_str = linea["descripcion"].to(str)
    descs_opciones = linea["descs_opciones"].to(list[str])

    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.select(
                    PedidoState.lista_productos,
                    value=rx.cond(PedidoState.lista_productos.contains(prod_str), prod_str, OPCION_NUEVO),
                    on_change=lambda v: PedidoState.seleccionar_producto_pendiente(oc_idx, l_idx, v),
                    size="1",
                    width="100%",
                ),
                rx.cond(
                    PedidoState.lista_productos.contains(prod_str),
                    rx.fragment(),
                    rx.input(
                        placeholder="Nuevo producto *",
                        value=prod_str,
                        on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "producto", v),
                        size="1",
                        width="100%",
                    ),
                ),
                spacing="1",
                width="140px",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.select(
                    descs_opciones,
                    value=rx.cond(descs_opciones.contains(desc_str), desc_str, OPCION_NUEVO),
                    on_change=lambda v: PedidoState.seleccionar_descripcion_pendiente(oc_idx, l_idx, v),
                    size="1",
                    width="100%",
                ),
                rx.cond(
                    descs_opciones.contains(desc_str),
                    rx.fragment(),
                    rx.input(
                        placeholder="Nueva descripción",
                        value=desc_str,
                        on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "descripcion", v),
                        size="1",
                        width="100%",
                    ),
                ),
                spacing="1",
                width="150px",
            )
        ),
        rx.table.cell(
            rx.input(
                type="number",
                value=linea["cantidad"].to(str),
                on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "cantidad", v),
                size="1",
                width="60px",
            )
        ),
        rx.table.cell(
            rx.input(
                type="number",
                value=linea["precio"].to(str),
                on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "precio", v),
                size="1",
                width="80px",
            )
        ),
        rx.table.cell(rx.text(linea["total_oc_fmt"].to(str), size="1", weight="medium")),
        rx.table.cell(
            rx.input(
                type="number",
                value=linea["cantidad_fac"].to(str),
                on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "cantidad_fac", v),
                size="1",
                width="60px",
            )
        ),
        rx.table.cell(
            rx.input(
                type="number",
                value=linea["precio_fac"].to(str),
                on_change=lambda v: PedidoState.actualizar_linea_pendiente(oc_idx, l_idx, "precio_fac", v),
                size="1",
                width="80px",
            )
        ),
        rx.table.cell(rx.text(linea["iva_fac_fmt"].to(str), size="1", color="green")),
        rx.table.cell(rx.text(linea["total_fac_fmt"].to(str), size="1", weight="bold", color="green")),
        rx.table.cell(
            rx.button(
                "X",
                color_scheme="red",
                variant="soft",
                size="1",
                on_click=lambda: PedidoState.quitar_linea_pendiente(oc_idx, l_idx),
            )
        ),
    )
def _card_oc_pendiente(oc: dict[str, Any], oc_idx: int) -> rx.Component:
    lineas = oc["lineas"].to(list[dict[str, Any]])
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.text(f"{oc['cliente']} ({oc['rut']})", weight="bold", size="3"),
                    rx.text(
                        f"OC: {oc['n_oc']} | HES: {oc['hes']} | Despacho: {oc['despacho']} | Fecha: {oc['fecha']}",
                        size="2",
                        color="gray",
                    ),
                    rx.hstack(
                        rx.badge(f"Total OC: {oc['total_oc_fmt']}", color_scheme="blue", variant="soft"),
                        rx.badge(f"Neto Fact.: {oc['neto_fac_fmt']}", color_scheme="green", variant="soft"),
                        rx.badge(f"IVA Fact.: {oc['iva_fac_fmt']}", color_scheme="green", variant="soft"),
                        rx.badge(f"Total Facturar: {oc['total_fac_fmt']}", color_scheme="green"),
                        spacing="2",
                        wrap="wrap",
                    ),
                    align="start",
                    spacing="1",
                ),
                rx.spacer(),
                rx.hstack(
                    rx.button(
                        "Enviar a Facturación",
                        color_scheme="green",
                        on_click=lambda: PedidoState.enviar_a_facturacion(oc["cliente"].to(str), oc["n_oc"].to(str)),
                    ),
                    rx.button(
                        "Eliminar",
                        color_scheme="red",
                        variant="soft",
                        on_click=lambda: PedidoState.eliminar_oc(oc["cliente"].to(str), oc["n_oc"].to(str)),
                    ),
                    spacing="2",
                ),
                width="100%",
                align="center",
            ),
            rx.accordion.root(
                rx.accordion.item(
                    header=rx.text("Ver / editar detalle de productos (OC vs Facturar)", size="2", weight="medium", color="blue"),
                    content=rx.vstack(
                        rx.table.root(
                            rx.table.header(
                                rx.table.row(
                                    rx.table.column_header_cell("Producto"),
                                    rx.table.column_header_cell("Descripción"),
                                    rx.table.column_header_cell("Cant. OC"),
                                    rx.table.column_header_cell("Precio OC"),
                                    rx.table.column_header_cell("Total OC"),
                                    rx.table.column_header_cell("Cant. Fact."),
                                    rx.table.column_header_cell("Precio Fact."),
                                    rx.table.column_header_cell("IVA Fact."),
                                    rx.table.column_header_cell("Total Fact."),
                                    rx.table.column_header_cell(""),
                                ),
                            ),
                            rx.table.body(
                                rx.foreach(lineas, lambda l, l_idx: _fila_detalle_oc(oc_idx, l, l_idx)),
                            ),
                            width="100%",
                            size="1",
                        ),
                        rx.hstack(
                            rx.button(
                                "+ Agregar Línea",
                                variant="outline",
                                size="1",
                                on_click=lambda: PedidoState.agregar_linea_pendiente(oc_idx),
                            ),
                            rx.button(
                                "Guardar Cambios",
                                color_scheme="blue",
                                size="1",
                                on_click=lambda: PedidoState.guardar_edicion_oc(oc_idx),
                            ),
                            rx.button(
                                "Cancelar",
                                color_scheme="gray",
                                variant="soft",
                                size="1",
                                on_click=PedidoState.cancelar_edicion_oc,
                            ),
                            rx.spacer(),
                            rx.badge(f"Total OC: {oc['total_oc_fmt']}", color_scheme="blue", variant="soft", size="2"),
                            rx.badge(f"Total Facturar: {oc['total_fac_fmt']}", color_scheme="green", size="2"),
                            width="100%",
                            spacing="2",
                            align="center",
                            padding_top="0.5em",
                        ),
                        width="100%",
                        spacing="2",
                    ),
                    value="detalle",
                ),
                collapsible=True,
                variant="ghost",
                width="100%",
            ),
            width="100%",
            spacing="2",
        ),
        width="100%",
    )

def _tab_pendientes() -> rx.Component:
    return rx.vstack(
        rx.button("Actualizar listado", variant="soft", on_click=PedidoState.cargar_todo),
        rx.foreach(PedidoState.ocs_pendientes, lambda oc, oc_idx: _card_oc_pendiente(oc, oc_idx)),
        width="100%",
        spacing="3",
    )

def _card_factura(fac: dict[str, Any]) -> rx.Component:
    return rx.card(
        rx.hstack(
            rx.vstack(
                rx.text(f"{fac['cliente']} ({fac['rut']})", weight="bold"),
                rx.text(f"Factura N° {fac['factura']} | OC: {fac['n_oc']} | Fecha: {fac['fecha']}", size="2"),
                rx.hstack(
                    rx.badge(f"Total OC: {fac['total_oc_fmt']}", color_scheme="blue", variant="soft"),
                    rx.badge(f"Total Facturado: {fac['total_fac_fmt']}", color_scheme="purple"),
                    spacing="2",
                ),
                align="start",
            ),
            rx.spacer(),
            rx.button(
                "Emitir Nota de Crédito",
                color_scheme="orange",
                on_click=lambda: PedidoState.emitir_nota_credito(
                    fac["cliente"].to(str),
                    fac["n_oc"].to(str),
                    fac["factura"].to(str),
                ),
            ),
            width="100%",
            align="center",
        ),
        width="100%",
    )

def _tab_notas_credito() -> rx.Component:
    return rx.vstack(
        rx.button("Actualizar facturas", variant="soft", on_click=PedidoState.cargar_todo),
        rx.foreach(PedidoState.facturas_activas, _card_factura),
        width="100%",
        spacing="3",
    )

@rx.page(route="/", on_load=PedidoState.cargar_todo)
def index() -> rx.Component:
    return rx.container(
        rx.heading("Gestión de Órdenes de Compra - Fullimex", size="7", margin_bottom="1em"),
        rx.tabs.root(
            rx.tabs.list(
                rx.tabs.trigger("1. Carga con IA", value="ia"),
                rx.tabs.trigger("2. Carga Manual", value="manual"),
                rx.tabs.trigger("3. OCs Pendientes", value="pendientes"),
                rx.tabs.trigger("4. Notas de Crédito", value="nc"),
            ),
            rx.tabs.content(_tab_ia(), value="ia", padding_top="1em"),
            rx.tabs.content(_formulario_pedido(), value="manual", padding_top="1em"),
            rx.tabs.content(_tab_pendientes(), value="pendientes", padding_top="1em"),
            rx.tabs.content(_tab_notas_credito(), value="nc", padding_top="1em"),
            default_value="ia",
            width="100%",
        ),
        max_width="1250px",
        padding="2em",
    )

app = rx.App()

