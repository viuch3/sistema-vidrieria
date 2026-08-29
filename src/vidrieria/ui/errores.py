"""Qué se le muestra al usuario cuando algo falla de verdad.

Un error no atrapado no puede cerrar la aplicación en silencio ni dejar una traza en
una consola que nadie mira. Se registra, se explica en una frase y se deja el detalle
técnico a un clic, para que se pueda copiar y mandar por WhatsApp.
"""

from __future__ import annotations

import logging
import sys
import traceback
from types import TracebackType

from PySide6.QtWidgets import QApplication, QMessageBox

from vidrieria.registro import archivo_de_registro

registro = logging.getLogger(__name__)


def mostrar_error(titulo: str, mensaje: str, detalle: str = "") -> None:
    """Un aviso con el detalle técnico plegado."""
    dialogo = QMessageBox(QMessageBox.Icon.Critical, titulo, mensaje)
    if detalle:
        dialogo.setDetailedText(detalle)
    dialogo.setInformativeText(f"El detalle quedó guardado en:\n{archivo_de_registro()}")
    dialogo.exec()


def _manejar(tipo: type[BaseException], valor: BaseException, rastro: TracebackType | None) -> None:
    if issubclass(tipo, KeyboardInterrupt):
        sys.__excepthook__(tipo, valor, rastro)
        return

    detalle = "".join(traceback.format_exception(tipo, valor, rastro))
    registro.error("Error no atrapado:\n%s", detalle)

    # Si la ventana ya no existe, no se puede mostrar nada: basta con haberlo escrito.
    if QApplication.instance() is None:
        return

    mostrar_error(
        "Algo salió mal",
        "La aplicación encontró un error inesperado.\n\n"
        "Puedes seguir trabajando, pero conviene revisar que lo último que hiciste "
        "haya quedado bien guardado.",
        detalle,
    )


def instalar() -> None:
    """Engancha el manejador para todo lo que no se atrape en su sitio."""
    sys.excepthook = _manejar
