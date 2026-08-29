"""El PDF que se le entrega al cliente."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

from vidrieria.reports.comun import (
    FONDO_ALTERNO,
    FONDO_ENCABEZADO,
    LINEA,
    TINTA,
    cantidad,
    documento,
    escapar,
    estilos,
    fecha_larga,
    pesos,
    pie_de_pagina,
)

ANCHOS = (78 * mm, 24 * mm, 18 * mm, 26 * mm, 28 * mm)


def _encabezado(cotizacion, negocio: Mapping[str, str], est) -> list:
    contacto = " · ".join(
        parte
        for parte in (
            negocio.get("negocio_nit") and f"NIT {negocio['negocio_nit']}",
            negocio.get("negocio_telefono"),
            negocio.get("negocio_direccion"),
        )
        if parte
    )

    izquierda = [
        Paragraph(escapar(negocio.get("negocio_nombre", "")), est["titulo"]),
        Paragraph(escapar(contacto), est["subtitulo"]),
    ]
    vence = cotizacion.fecha + timedelta(days=cotizacion.vigencia_dias)
    derecha = [
        Paragraph(f"<b>Cotización {cotizacion.referencia}</b>", est["normal"]),
        Paragraph(escapar(fecha_larga(cotizacion.fecha)), est["subtitulo"]),
        Paragraph(f"Válida hasta el {escapar(fecha_larga(vence))}", est["subtitulo"]),
    ]

    tabla = Table([[izquierda, derecha]], colWidths=(104 * mm, 70 * mm))
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return [tabla, Spacer(1, 6 * mm)]


def _datos_del_cliente(cotizacion, est) -> list:
    cliente = cotizacion.cliente
    lineas = [f"<b>Cliente:</b> {escapar(cliente.nombre)}"]
    if cliente.telefono:
        lineas.append(f"<b>Teléfono:</b> {escapar(cliente.telefono)}")
    if cotizacion.direccion_obra or cliente.direccion:
        lineas.append(f"<b>Obra:</b> {escapar(cotizacion.direccion_obra or cliente.direccion)}")
    return [Paragraph(" &nbsp;&nbsp;·&nbsp;&nbsp; ".join(lineas), est["normal"]), Spacer(1, 4 * mm)]


def _descripcion_del_item(item, est):
    detalle = f"{item.ancho} × {item.alto} m"
    extras = ", ".join(f"{clave}: {valor}" for clave, valor in (item.variables or {}).items())
    if extras:
        detalle = f"{detalle} · {extras}"
    return Paragraph(
        f"<b>{escapar(item.descripcion)}</b><br/>{escapar(detalle)}", est["celda"]
    )


def _tabla_de_renglones(cotizacion, est) -> Table:
    filas = [["Descripción", "Medidas", "Cant.", "Valor unitario", "Valor total"]]
    for item in cotizacion.items:
        unitario = item.total / item.cantidad if item.cantidad else item.total
        filas.append(
            [
                _descripcion_del_item(item, est),
                f"{item.ancho} × {item.alto}",
                cantidad(item.cantidad),
                pesos(unitario),
                pesos(item.total),
            ]
        )

    tabla = Table(filas, colWidths=ANCHOS, repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FONDO_ENCABEZADO),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.4, LINEA),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO_ALTERNO]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tabla


def _totales(cotizacion, est) -> Table:
    filas = [["Subtotal", pesos(cotizacion.total_sin_iva)]]
    if cotizacion.total_iva:
        filas.append([f"IVA ({cotizacion.iva_pct * 100:.0f} %)", pesos(cotizacion.total_iva)])
    filas.append(["Total", pesos(cotizacion.total)])

    tabla = Table(filas, colWidths=(40 * mm, 34 * mm), hAlign="RIGHT")
    tabla.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, LINEA),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tabla


def generar(cotizacion, negocio: Mapping[str, str], destino: Path) -> Path:
    """Escribe el PDF de la cotización y devuelve la ruta."""
    est = estilos()
    doc = documento(
        destino,
        titulo=f"Cotización {cotizacion.referencia}",
        autor=negocio.get("negocio_nombre", ""),
    )

    elementos: list = []
    elementos += _encabezado(cotizacion, negocio, est)
    elementos += _datos_del_cliente(cotizacion, est)
    elementos.append(_tabla_de_renglones(cotizacion, est))
    elementos.append(Spacer(1, 5 * mm))
    elementos.append(_totales(cotizacion, est))

    anticipo = (cotizacion.total * cotizacion.anticipo_pct).quantize(Decimal("0.01"))
    cierre = [
        Spacer(1, 8 * mm),
        Paragraph(
            f"<b>Anticipo para iniciar:</b> {pesos(anticipo)} "
            f"({cotizacion.anticipo_pct * 100:.0f} %)",
            est["normal"],
        ),
    ]
    if cotizacion.notas:
        cierre.append(Spacer(1, 3 * mm))
        cierre.append(Paragraph(escapar(cotizacion.notas), est["normal"]))
    if negocio.get("condiciones"):
        cierre.append(Spacer(1, 4 * mm))
        cierre.append(Paragraph(escapar(negocio["condiciones"]), est["pie"]))
    elementos.append(KeepTogether(cierre))

    doc.build(
        elementos,
        onFirstPage=pie_de_pagina(negocio.get("negocio_nombre", "")),
        onLaterPages=pie_de_pagina(negocio.get("negocio_nombre", "")),
    )
    return Path(destino)
