"""Piezas compartidas por los documentos: formato de plata, fechas y estilos."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate

from vidrieria.core.formato import cantidad, fecha_larga, pesos, porcentaje

__all__ = [
    "cantidad", "fecha_larga", "pesos", "porcentaje",
    "documento", "escapar", "estilos", "pie_de_pagina",
    "TINTA", "SUAVE", "LINEA", "FONDO_ENCABEZADO", "FONDO_ALTERNO",
]

TINTA = colors.HexColor("#1f2933")
SUAVE = colors.HexColor("#616e7c")
LINEA = colors.HexColor("#cbd2d9")
FONDO_ENCABEZADO = colors.HexColor("#e4e7eb")
FONDO_ALTERNO = colors.HexColor("#f5f7fa")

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
