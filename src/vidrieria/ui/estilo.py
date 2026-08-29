"""Apariencia de la aplicación.

La idea es un aire industrial: gris neutro, un solo color de acento, esquinas apenas
redondeadas y títulos de sección en versalitas. Nada de degradados ni sombras: este
programa se usa ocho horas al día en un taller, no se mira una vez.

Los colores se calculan según el tema del sistema. Fijarlos a mano deja la aplicación
ilegible para quien tenga el Mac en modo claro (o en oscuro, según por dónde se falle).

Se puede desactivar con  VIDRIERIA_SIN_ESTILO=1  para ver la apariencia nativa.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Paleta:
    """Los pocos colores que usa la interfaz."""

    borde: str
    borde_suave: str
    tenue: str
    tarjeta: str
    acento: str
    acento_encima: str
    acento_texto: str
    verde: str
    rojo: str


CLARO = Paleta(
    borde="#d3d8de",
    borde_suave="#e8ebef",
    tenue="#6b7683",
    tarjeta="#ffffff",
    acento="#3a6ea5",
    acento_encima="#4a80b8",
    acento_texto="#ffffff",
    verde="#2f7d46",
    rojo="#b3453a",
)

OSCURO = Paleta(
    borde="#3a4048",
    borde_suave="#2c3138",
    tenue="#9aa4b0",
    tarjeta="#22262c",
    acento="#4a80b8",
    acento_encima="#5a90c8",
    acento_texto="#ffffff",
    verde="#5fb87a",
    rojo="#e07a6e",
)


def es_tema_oscuro(app: QApplication) -> bool:
    """El Mac puede estar en claro o en oscuro, y cambiar sin cerrar el programa."""
    fondo = app.palette().color(QPalette.ColorRole.Window)
    return fondo.lightness() < 128


def paleta_actual(app: QApplication) -> Paleta:
    return OSCURO if es_tema_oscuro(app) else CLARO


def hoja_de_estilo(p: Paleta) -> str:
    return f"""
    QWidget {{ font-size: 13px; }}

    /* --- pestañas --- */
    QTabWidget::pane {{
        border: 1px solid {p.borde};
        border-radius: 8px;
        top: -1px;
    }}
    QTabBar::tab {{
        padding: 7px 18px;
        margin-right: 3px;
        border: 1px solid transparent;
        border-radius: 6px;
        color: {p.tenue};
    }}
    QTabBar::tab:selected {{
        background: {p.acento};
        color: {p.acento_texto};
        font-weight: 600;
    }}
    QTabBar::tab:hover:!selected {{ background: {p.borde_suave}; color: palette(text); }}

    /* --- secciones --- */
    QGroupBox {{
        border: 1px solid {p.borde};
        border-radius: 8px;
        margin-top: 15px;
        padding: 16px 12px 12px 12px;
        background: {p.tarjeta};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 6px;
        color: {p.tenue};
        font-size: 11px;
        font-weight: 700;
    }}

    /* --- botones --- */
    QPushButton {{
        padding: 6px 14px;
        border: 1px solid {p.borde};
        border-radius: 6px;
        background: {p.tarjeta};
    }}
    QPushButton:hover {{ border-color: {p.acento}; }}
    QPushButton:pressed {{ background: {p.borde_suave}; }}
    QPushButton:disabled {{ color: {p.tenue}; border-color: {p.borde_suave}; }}
    QPushButton#primario {{
        background: {p.acento};
        border-color: {p.acento};
        color: {p.acento_texto};
        font-weight: 600;
    }}
    QPushButton#primario:hover {{ background: {p.acento_encima}; border-color: {p.acento_encima}; }}
    QPushButton#primario:disabled {{
        background: {p.borde_suave};
        border-color: {p.borde};
        color: {p.tenue};
    }}

    /* --- campos --- */
    QLineEdit, QTextEdit, QComboBox, QDateEdit {{
        padding: 5px 8px;
        border: 1px solid {p.borde};
        border-radius: 6px;
        background: palette(base);
        selection-background-color: {p.acento};
        selection-color: {p.acento_texto};
    }}
    QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus {{
        border-color: {p.acento};
    }}
    QLineEdit:disabled, QComboBox:disabled {{ color: {p.tenue}; }}

    /* La flecha se dibuja con bordes: al dar estilo al campo, Qt deja de pintar la
       nativa y el desplegable parece un cuadro de texto cualquiera. */
    QComboBox::drop-down, QDateEdit::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        border: none;
        width: 22px;
    }}
    QComboBox::down-arrow, QDateEdit::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
        border-left: 5px solid transparent;
        border-right: 5px solid transparent;
        border-top: 6px solid {p.tenue};
        margin-right: 7px;
    }}

    /* --- tablas y listas --- */
    QTableWidget, QListWidget {{
        border: 1px solid {p.borde};
        border-radius: 6px;
        background: palette(base);
        gridline-color: {p.borde_suave};
        alternate-background-color: {p.borde_suave};
    }}
    QTableWidget::item {{ padding: 5px 4px; }}
    QTableWidget::item:selected, QListWidget::item:selected {{
        background: {p.acento};
        color: {p.acento_texto};
    }}
    QListWidget::item {{
        padding: 9px 8px;
        border-bottom: 1px solid {p.borde_suave};
    }}
    QHeaderView::section {{
        background: {p.tarjeta};
        color: {p.tenue};
        padding: 7px 6px;
        border: none;
        border-bottom: 1px solid {p.borde};
        font-weight: 700;
        font-size: 11px;
    }}
    QTableCornerButton::section {{ background: {p.tarjeta}; border: none; }}

    /* --- varios --- */
    QScrollArea {{ border: none; background: transparent; }}
    QSplitter::handle {{ background: {p.borde}; }}
    QStatusBar {{ border-top: 1px solid {p.borde}; color: {p.tenue}; }}

    QLabel#cifraGrande {{ font-size: 16px; font-weight: 700; }}
    QLabel#cifraBuena {{ font-size: 15px; font-weight: 700; color: {p.verde}; }}
    QLabel#cifraMala {{ font-size: 15px; font-weight: 700; color: {p.rojo}; }}
    QLabel#pista {{ color: {p.tenue}; }}
    """


def aplicar(app: QApplication) -> None:
    """Pone la hoja de estilo, salvo que se pida la apariencia nativa."""
    if os.environ.get("VIDRIERIA_SIN_ESTILO"):
        return
    app.setStyleSheet(hoja_de_estilo(paleta_actual(app)))
