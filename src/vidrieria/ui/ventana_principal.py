"""Ventana principal: una pestaña por módulo.

El orden de las pestañas es el orden en que se usa el sistema: primero se cotiza,
después se produce, después se cobra, y aparte se anota en qué se gastó. La
configuración va al final porque se toca una vez al mes.
"""

from __future__ import annotations

import logging

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from vidrieria import __version__
from vidrieria.config import cargar_config
from vidrieria.db.session import sesion_de_trabajo, version_postgres
from vidrieria.services import parametros
from vidrieria.ui.panel_cartera import PanelCartera
from vidrieria.ui.panel_cotizador import PanelCotizador
from vidrieria.ui.panel_gastos import PanelGastos
from vidrieria.ui.panel_materiales import PanelMateriales
from vidrieria.ui.panel_parametros import PanelParametros
from vidrieria.ui.panel_productos import PanelProductos
from vidrieria.ui import acerca_de
from vidrieria.ui.panel_tablero import PanelTablero

registro = logging.getLogger(__name__)


class VentanaPrincipal(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        config = cargar_config()
        self.setWindowTitle(config.nombre_app)
        self.resize(1180, 760)

        self.cotizador = PanelCotizador()
        self.tablero = PanelTablero()
        self.cartera = PanelCartera()
        self.gastos = PanelGastos()
        self.materiales = PanelMateriales()
        self.productos = PanelProductos()
        self.parametros = PanelParametros()

        self.pestañas = QTabWidget()
        self.pestañas.addTab(self.cotizador, "Cotizar")
        self.pestañas.addTab(self.tablero, "Taller")
        self.pestañas.addTab(self.cartera, "Cartera")
        self.pestañas.addTab(self.gastos, "Gastos")
        self.pestañas.addTab(self.materiales, "Materiales")
        self.pestañas.addTab(self.productos, "Productos y recetas")
        self.pestañas.addTab(self.parametros, "Configuración")
        self.pestañas.currentChanged.connect(self._al_cambiar_de_pestaña)

        self.pestañas.setDocumentMode(True)

        centro = QWidget()
        marco = QVBoxLayout(centro)
        marco.setContentsMargins(12, 10, 12, 10)
        marco.addWidget(self.pestañas)
        self.setCentralWidget(centro)
        self._armar_menu()

        self.statusBar().showMessage(self._estado_base_datos())
        self.statusBar().addPermanentWidget(self._etiqueta_version())

    def _armar_menu(self) -> None:
        """Menú mínimo: lo que hace falta para dar soporte por teléfono.

        En macOS, «Acerca de» y «Salir» los mueve el sistema al menú de la
        aplicación; por eso llevan el rol correspondiente.
        """
        barra = self.menuBar()

        archivo = barra.addMenu("Archivo")
        actualizar = QAction("Actualizar la pestaña", self)
        actualizar.setShortcut(QKeySequence.StandardKey.Refresh)
        actualizar.triggered.connect(
            lambda: self._al_cambiar_de_pestaña(self.pestañas.currentIndex())
        )
        archivo.addAction(actualizar)

        salir = QAction("Salir", self)
        salir.setMenuRole(QAction.MenuRole.QuitRole)
        salir.triggered.connect(self.close)
        archivo.addAction(salir)

        ayuda = barra.addMenu("Ayuda")
        sobre = QAction(f"Acerca de {cargar_config().nombre_app}", self)
        sobre.setMenuRole(QAction.MenuRole.AboutRole)
        sobre.triggered.connect(lambda: acerca_de.mostrar(self))
        ayuda.addAction(sobre)

    def _etiqueta_version(self) -> QLabel:
        etiqueta = QLabel(f"v{__version__}")
        etiqueta.setObjectName("pista")
        return etiqueta

    def _al_cambiar_de_pestaña(self, indice: int) -> None:
        """Cada pestaña relee al mostrarse.

        Un precio cambiado en Materiales tiene que verse en el cotizador sin cerrar
        la aplicación, y el taller tiene que reflejar el abono que se acaba de
        registrar en Cartera.
        """
        panel = self.pestañas.widget(indice)
        recargar = getattr(panel, "recargar", None)
        if callable(recargar):
            try:
                recargar()
            except Exception:  # noqa: BLE001 - no vale la pena tumbar la ventana
                registro.exception("No se pudo recargar la pestaña %s", indice)
                self.statusBar().showMessage("No se pudo recargar la pestaña.", 5000)

    def _estado_base_datos(self) -> str:
        try:
            version = version_postgres()
        except Exception as error:  # noqa: BLE001 - se muestra, no se propaga
            return f"⚠  Sin conexión a la base de datos ({type(error).__name__})"
        return f"✓  Conectado a {version.split(' on ')[0]}"


def preparar_datos() -> None:
    """Deja creados los parámetros de arranque la primera vez que se abre."""
    with sesion_de_trabajo() as sesion:
        parametros.asegurar(sesion)
