"""Piezas compartidas por los documentos: formato de plata, fechas y estilos."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate

TINTA = colors.HexColor("#1f2933")
SUAVE = colors.HexColor("#616e7c")
LINEA = colors.HexColor("#cbd2d9")
FONDO_ENCABEZADO = colors.HexColor("#e4e7eb")
FONDO_ALTERNO = colors.HexColor("#f5f7fa")

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def pesos(valor: Decimal | int | float) -> str:
    """Formato colombiano: separador de miles con punto y sin centavos.

    Los centavos existen en la base pero no en la caja: nadie cobra 60 centavos.
    """
    return "$ " + f"{Decimal(valor):,.0f}".replace(",", ".")


def cantidad(valor: Decimal) -> str:
    """Cantidades sin ceros de relleno: 11.88, 8, 3.5."""
    texto = f"{Decimal(valor):.4f}".rstrip("0").rstrip(".")
    return (texto or "0").replace(".", ",")


def porcentaje(valor: Decimal) -> str:
    return f"{Decimal(valor) * 100:.0f} %"


def fecha_larga(dia: date) -> str:
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def escapar(texto: str | None) -> str:
    """Los Paragraph de ReportLab interpretan etiquetas: hay que escapar el texto."""
    if not texto:
        return ""
    return str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def estilos() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle(
            "titulo", parent=base["Heading1"], fontSize=18, leading=22, textColor=TINTA
        ),
        "subtitulo": ParagraphStyle(
            "subtitulo", parent=base["Normal"], fontSize=10, leading=14, textColor=SUAVE
        ),
        "normal": ParagraphStyle(
            "cuerpo", parent=base["Normal"], fontSize=9.5, leading=13, textColor=TINTA
        ),
        "celda": ParagraphStyle(
            "celda", parent=base["Normal"], fontSize=8.5, leading=11, textColor=TINTA
        ),
        "pie": ParagraphStyle(
            "pie", parent=base["Normal"], fontSize=8, leading=11, textColor=SUAVE
        ),
    }


def documento(destino: Path, titulo: str, autor: str) -> SimpleDocTemplate:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    return SimpleDocTemplate(
        str(destino),
        pagesize=letter,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=titulo,
        author=autor,
    )


def pie_de_pagina(texto: str):
    """Devuelve la función que ReportLab llama al cerrar cada página."""

    def dibujar(lienzo, doc) -> None:
        lienzo.saveState()
        lienzo.setFont("Helvetica", 7.5)
        lienzo.setFillColor(SUAVE)
        lienzo.drawString(18 * mm, 12 * mm, texto)
        lienzo.drawRightString(letter[0] - 18 * mm, 12 * mm, f"Página {doc.page}")
        lienzo.restoreState()

    return dibujar
