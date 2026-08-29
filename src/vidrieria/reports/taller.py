"""La orden de trabajo que va al taller.

Se arma desde `core.documentos`, que entrega una estructura sin ningún dato de
plata. Este archivo no *decide* ocultar precios: no los tiene.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

from vidrieria.core.documentos import orden_de_taller, resumen_de_materiales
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
    pie_de_pagina,
)

ESTILO_TABLA = TableStyle(
    [
        ("BACKGROUND", (0, 0), (-1, 0), FONDO_ENCABEZADO),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, LINEA),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO_ALTERNO]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
)


def _bloque_de_pieza(numero: int, pieza, est) -> KeepTogether:
    encabezado = f"{numero}. {escapar(pieza.descripcion)} — {escapar(pieza.medidas)}"
    detalle = [f"Cantidad: {cantidad(pieza.cantidad)}"]
    detalle += [f"{clave}: {valor}" for clave, valor in pieza.variables.items()]

    filas = [["Material", "Cantidad", "Unidad"]]
    for material in pieza.materiales:
        nombre = material.material + (f" ({material.nota})" if material.nota else "")
        filas.append([nombre, cantidad(material.cantidad), material.unidad])

    tabla = Table(filas, colWidths=(96 * mm, 40 * mm, 38 * mm))
    tabla.setStyle(ESTILO_TABLA)

    return KeepTogether(
        [
            Paragraph(f"<b>{encabezado}</b>", est["normal"]),
            Paragraph(escapar(" · ".join(detalle)), est["subtitulo"]),
            Spacer(1, 2 * mm),
            tabla,
            Spacer(1, 6 * mm),
        ]
    )


def generar(cotizacion, negocio: Mapping[str, str], destino: Path) -> Path:
    """Escribe la orden de taller y devuelve la ruta."""
    est = estilos()
    doc = documento(
        destino,
        titulo=f"Orden de trabajo {cotizacion.referencia}",
        autor=negocio.get("negocio_nombre", ""),
    )

    obra = cotizacion.direccion_obra or cotizacion.cliente.direccion or "—"
    elementos: list = [
        Paragraph(f"Orden de trabajo {cotizacion.referencia}", est["titulo"]),
        Paragraph(
            escapar(
                f"{cotizacion.cliente.nombre} · {fecha_larga(cotizacion.fecha)} · Obra: {obra}"
            ),
            est["subtitulo"],
        ),
        Spacer(1, 6 * mm),
    ]

    piezas = orden_de_taller(cotizacion.items)
    for numero, pieza in enumerate(piezas, start=1):
        elementos.append(_bloque_de_pieza(numero, pieza, est))

    filas = [["Material", "Total", "Unidad"]]
    for material in resumen_de_materiales(piezas):
        filas.append([material.material, cantidad(material.cantidad), material.unidad])

    resumen = Table(filas, colWidths=(96 * mm, 40 * mm, 38 * mm))
    resumen.setStyle(ESTILO_TABLA)
    elementos.append(
        KeepTogether(
            [
                Paragraph("<b>Total de materiales del trabajo</b>", est["normal"]),
                Spacer(1, 2 * mm),
                resumen,
            ]
        )
    )

    if cotizacion.notas:
        elementos.append(Spacer(1, 5 * mm))
        elementos.append(Paragraph(f"<b>Notas:</b> {escapar(cotizacion.notas)}", est["normal"]))

    pie = pie_de_pagina(f"{negocio.get('negocio_nombre', '')} · documento interno de taller")
    doc.build(elementos, onFirstPage=pie, onLaterPages=pie)
    return Path(destino)
