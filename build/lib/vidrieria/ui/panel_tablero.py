"""Tablero del taller: en qué va cada trabajo.

Las columnas son los estados de `core.estados`, y los botones que aparecen son
exactamente las transiciones permitidas desde el estado del trabajo elegido. Si
mañana cambia una regla, cambia en core y esta pantalla la obedece sola.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vidrieria.core.estados import ETIQUETAS, Estado, siguientes
from vidrieria.core.formato import fecha_corta, pesos
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.reports import taller as pdf_taller
from vidrieria.services import cotizaciones, parametros
from vidrieria.ui import comun

# La primera columna junta lo que todavía no es un trabajo: borradores y enviadas.
COLUMNAS: tuple[tuple[str, tuple[Estado, ...]], ...] = (
    ("Cotizado", (Estado.BORRADOR, Estado.ENVIADA)),
    ("Aprobado", (Estado.APROBADA,)),
    ("En producción", (Estado.EN_PRODUCCION,)),
    ("En instalación", (Estado.EN_INSTALACION,)),
)


class PanelTablero(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._seleccion: tuple[int, Estado] | None = None
        self.listas: list[QListWidget] = []

        columnas = QHBoxLayout()
        for titulo, _estados in COLUMNAS:
            lista = QListWidget()
            lista.itemSelectionChanged.connect(self._al_seleccionar)
            self.listas.append(lista)

            caja = QGroupBox(titulo)
            contenido = QVBoxLayout(caja)
            contenido.addWidget(lista)
            columnas.addWidget(caja)

        self.detalle = QLabel("Elige un trabajo para moverlo.")
        self.detalle.setWordWrap(True)

        self.acciones = QHBoxLayout()

        recargar = QPushButton("Actualizar")
        recargar.clicked.connect(self.recargar)

        pie = QHBoxLayout()
        pie.addWidget(self.detalle, 1)
        pie.addLayout(self.acciones)
        pie.addWidget(recargar)

        disposicion = QVBoxLayout(self)
        disposicion.addLayout(columnas, 1)
        disposicion.addLayout(pie)

        self.recargar()

    # --- datos ---

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            trabajos = [
                {
                    "id": cotizacion.id,
                    "numero": cotizacion.numero,
                    "cliente": cotizacion.cliente.nombre,
                    "estado": Estado(cotizacion.estado),
                    "fecha": cotizacion.fecha,
                    "total": cotizacion.total,
                    "saldo": cotizaciones.resumen_de_cobro(cotizacion).saldo,
                }
                for cotizacion in cotizaciones.todas(sesion)
            ]

        for lista, (_titulo, estados) in zip(self.listas, COLUMNAS, strict=True):
            lista.blockSignals(True)
            lista.clear()
            for trabajo in trabajos:
                if trabajo["estado"] not in estados:
                    continue
                texto = (
                    f"N.º {trabajo['numero']} · {trabajo['cliente']}\n"
                    f"{fecha_corta(trabajo['fecha'])} · {pesos(trabajo['total'])}"
                )
                if trabajo["saldo"] > 0:
                    texto += f" · debe {pesos(trabajo['saldo'])}"
                item = QListWidgetItem(texto)
                item.setData(comun.DATO, (trabajo["id"], str(trabajo["estado"])))
                lista.addItem(item)
            lista.blockSignals(False)

        self._seleccion = None
        self._pintar_acciones()

    def _al_seleccionar(self) -> None:
        emisor = self.sender()
        for lista in self.listas:
            if lista is not emisor:
                lista.blockSignals(True)
                lista.clearSelection()
                lista.blockSignals(False)

        item = emisor.currentItem() if emisor is not None else None
        if item is None:
            self._seleccion = None
        else:
            cotizacion_id, estado = item.data(comun.DATO)
            self._seleccion = (int(cotizacion_id), Estado(estado))
        self._pintar_acciones()

    def _pintar_acciones(self) -> None:
        while self.acciones.count():
            elemento = self.acciones.takeAt(0)
            widget = elemento.widget()
            if widget is not None:
                widget.deleteLater()

        if self._seleccion is None:
            self.detalle.setText("Elige un trabajo para moverlo.")
            return

        _cotizacion_id, estado = self._seleccion
        self.detalle.setText(f"Estado actual: <b>{ETIQUETAS[estado]}</b>")

        for destino in siguientes(estado):
            boton = QPushButton(f"→ {ETIQUETAS[destino]}")
            boton.clicked.connect(lambda _=False, d=destino: self._mover(d))
            self.acciones.addWidget(boton)

        orden = QPushButton("Orden de taller")
        orden.clicked.connect(self._orden_de_taller)
        self.acciones.addWidget(orden)

    # --- acciones ---

    def _mover(self, destino: Estado) -> None:
        if self._seleccion is None:
            return
        cotizacion_id, _estado = self._seleccion
        try:
            with sesion_de_trabajo() as sesion:
                cotizacion = cotizaciones.obtener(sesion, cotizacion_id)
                cotizaciones.cambiar_estado(sesion, cotizacion, destino)
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return
        self.recargar()

    def _orden_de_taller(self) -> None:
        if self._seleccion is None:
            return
        cotizacion_id, _estado = self._seleccion

        with sesion_de_trabajo() as sesion:
            numero = cotizaciones.obtener(sesion, cotizacion_id).numero

        destino, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar orden de taller",
            str(Path.home() / "Desktop" / f"Orden-taller-{numero}.pdf"),
            "PDF (*.pdf)",
        )
        if not destino:
            return

        try:
            with sesion_de_trabajo() as sesion:
                cotizacion = cotizaciones.obtener(sesion, cotizacion_id)
                ruta = pdf_taller.generar(cotizacion, parametros.leer_todos(sesion), Path(destino))
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        comun.informar(self, f"Guardado en {ruta}")
