"""Piezas que repiten todas las pantallas: tablas, avisos y conversión de texto.

Regla de esta capa: **nada de lógica de negocio**. Aquí solo se arma la ventana y se
traduce lo que escribe el usuario a números; las decisiones las toma `services`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from vidrieria.core.formato import NumeroInvalido, a_numero

A_LA_DERECHA = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
DATO = Qt.ItemDataRole.UserRole


class EntradaInvalida(ValueError):
    """Lo que se escribió en un campo no sirve."""


def aviso(padre: QWidget | None, texto: object, titulo: str = "Atención") -> None:
    QMessageBox.warning(padre, titulo, str(texto))


def informar(padre: QWidget | None, texto: object, titulo: str = "Listo") -> None:
    QMessageBox.information(padre, titulo, str(texto))


def confirmar(padre: QWidget | None, texto: str, titulo: str = "Confirmar") -> bool:
    respuesta = QMessageBox.question(
        padre,
        titulo,
        texto,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
    )
    return respuesta == QMessageBox.StandardButton.Yes


def tabla(
    columnas: Sequence[str], estirar: int | tuple[int, ...] | None = 0
) -> QTableWidget:
    """Una tabla de solo lectura.

    `estirar` dice qué columnas se reparten el espacio sobrante. Con una sola, esa
    columna se lleva todo el ancho de la ventana, que en una pantalla grande deja
    una columna gigante al lado de otras diminutas; por eso acepta varias.
    """
    widget = QTableWidget(0, len(columnas))
    widget.setHorizontalHeaderLabels(list(columnas))
    widget.verticalHeader().setVisible(False)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setAlternatingRowColors(True)

    encabezado = widget.horizontalHeader()
    encabezado.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

    columnas_estiradas = () if estirar is None else (
        (estirar,) if isinstance(estirar, int) else tuple(estirar)
    )
    for indice in columnas_estiradas:
        if 0 <= indice < len(columnas):
            encabezado.setSectionResizeMode(indice, QHeaderView.ResizeMode.Stretch)
    return widget


def celda(texto: object, *, derecha: bool = False, dato: object = None) -> QTableWidgetItem:
    item = QTableWidgetItem("" if texto is None else str(texto))
    if derecha:
        item.setTextAlignment(A_LA_DERECHA)
    if dato is not None:
        item.setData(DATO, dato)
    return item


def llenar(widget: QTableWidget, filas: Iterable[Sequence[object]]) -> None:
    """Reemplaza el contenido de la tabla."""
    widget.setRowCount(0)
    for fila in filas:
        numero = widget.rowCount()
        widget.insertRow(numero)
        for columna, valor in enumerate(fila):
            item = valor if isinstance(valor, QTableWidgetItem) else celda(valor)
            widget.setItem(numero, columna, item)


def seleccionado(widget: QTableWidget) -> object | None:
    """El dato guardado en la primera celda de la fila seleccionada."""
    fila = widget.currentRow()
    if fila < 0:
        return None
    item = widget.item(fila, 0)
    return None if item is None else item.data(DATO)


def a_decimal(texto: str, campo: str, *, obligatorio: bool = True) -> Decimal | None:
    """Convierte lo escrito a Decimal aceptando coma o punto decimal."""
    if not (texto or "").strip():
        if obligatorio:
            raise EntradaInvalida(f"Falta {campo}.")
        return None
    try:
        return a_numero(texto)
    except NumeroInvalido as error:
        raise EntradaInvalida(f"{campo.capitalize()}: {error}") from error


def a_medida(texto: str, campo: str) -> Decimal:
    """Medidas en metros: aquí el punto sí es decimal (1.20 y 1,20 valen igual)."""
    texto = (texto or "").strip().replace(",", ".")
    if not texto:
        raise EntradaInvalida(f"Falta {campo}.")
    try:
        return Decimal(texto)
    except InvalidOperation as error:
        raise EntradaInvalida(f"{campo.capitalize()} tiene que ser un número.") from error
