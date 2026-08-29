"""Cartera: quién debe, cuánto, y qué entró en caja.

Es el módulo que evita que se quede plata en la calle. La lista de arriba responde
«¿quién me debe?» de un vistazo; la de abajo, «¿cuánto entró esta semana?».
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vidrieria.core.formato import fecha_corta, pesos
from vidrieria.core.tipos import ETIQUETA_MEDIO, MedioPago
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import caja, cotizaciones
from vidrieria.ui import comun


def _fecha(widget: QDateEdit) -> date:
    return widget.date().toPython()


class PanelCartera(QWidget):
    def __init__(self) -> None:
        super().__init__()

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(self._grupo_pendientes(), 3)
        disposicion.addWidget(self._grupo_abono())
        disposicion.addWidget(self._grupo_ingresos(), 2)

        self.recargar()

    # --- construcción ---

    def _grupo_pendientes(self) -> QGroupBox:
        self.tabla = comun.tabla(
            ["Cliente", "Cotización", "Fecha", "Estado", "Total", "Abonado", "Saldo"],
            estirar=(0, 3),
        )
        self.tabla.itemSelectionChanged.connect(self._al_seleccionar)

        self.resumen = QLabel("")
        self.resumen.setObjectName("cifraGrande")

        grupo = QGroupBox("Quién debe")
        contenido = QVBoxLayout(grupo)
        contenido.addWidget(self.tabla)
        contenido.addWidget(self.resumen)
        return grupo

    def _grupo_abono(self) -> QGroupBox:
        self.destino = QLabel("Elige un trabajo de la lista.")
        self.monto = QLineEdit()
        self.monto.setPlaceholderText("200.000")
        self.monto.setMaximumWidth(140)
        self.medio = QComboBox()
        for valor, etiqueta in ETIQUETA_MEDIO.items():
            self.medio.addItem(etiqueta, str(valor))
        self.fecha_abono = QDateEdit(QDate.currentDate())
        self.fecha_abono.setCalendarPopup(True)
        self.nota = QLineEdit()
        self.nota.setPlaceholderText("nota (opcional)")

        registrar = QPushButton("Registrar abono")
        registrar.setObjectName("primario")
        registrar.clicked.connect(self._registrar)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Monto"))
        fila.addWidget(self.monto)
        fila.addWidget(QLabel("Medio"))
        fila.addWidget(self.medio)
        fila.addWidget(QLabel("Fecha"))
        fila.addWidget(self.fecha_abono)
        fila.addWidget(self.nota, 1)
        fila.addWidget(registrar)

        grupo = QGroupBox("Registrar un abono")
        contenido = QVBoxLayout(grupo)
        contenido.addWidget(self.destino)
        contenido.addLayout(fila)
        return grupo

    def _grupo_ingresos(self) -> QGroupBox:
        hoy = QDate.currentDate()
        self.desde = QDateEdit(hoy.addDays(-7))
        self.hasta = QDateEdit(hoy)
        for campo in (self.desde, self.hasta):
            campo.setCalendarPopup(True)

        ver = QPushButton("Ver")
        ver.clicked.connect(self._ver_ingresos)

        self.tabla_ingresos = comun.tabla(
            ["Fecha", "Cliente", "Cotización", "Medio", "Monto"], estirar=1
        )
        self.total_ingresos = QLabel("")
        self.total_ingresos.setObjectName("cifraGrande")

        # Dónde quedó la plata: lo que entró en efectivo tiene que estar en el cajón.
        self.tabla_medios = comun.tabla(["Dónde entró", "Monto", "Parte"], estirar=(0,))
        self.tabla_medios.setMaximumWidth(320)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Desde"))
        fila.addWidget(self.desde)
        fila.addWidget(QLabel("Hasta"))
        fila.addWidget(self.hasta)
        fila.addWidget(ver)
        fila.addStretch(1)
        fila.addWidget(self.total_ingresos)

        columnas = QHBoxLayout()
        columnas.addWidget(self.tabla_ingresos, 1)
        columnas.addWidget(self.tabla_medios)

        grupo = QGroupBox("Lo que entró")
        contenido = QVBoxLayout(grupo)
        contenido.addLayout(fila)
        contenido.addLayout(columnas)
        return grupo

    # --- datos ---

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            pendientes = [
                {
                    "id": cotizacion.id,
                    "numero": cotizacion.referencia,
                    "cliente": cotizacion.cliente.nombre,
                    "fecha": cotizacion.fecha,
                    "estado": str(cotizacion.estado),
                    "total": resumen.total,
                    "pagado": resumen.pagado,
                    "saldo": resumen.saldo,
                }
                for cotizacion, resumen in cotizaciones.pendientes_de_cobro(sesion)
            ]

        comun.llenar(
            self.tabla,
            [
                [
                    comun.celda(fila["cliente"], dato=fila["id"]),
                    fila["numero"],
                    fecha_corta(fila["fecha"]),
                    fila["estado"].replace("_", " ").capitalize(),
                    comun.celda(pesos(fila["total"]), derecha=True),
                    comun.celda(pesos(fila["pagado"]), derecha=True),
                    comun.celda(pesos(fila["saldo"]), derecha=True),
                ]
                for fila in pendientes
            ],
        )

        total = sum((fila["saldo"] for fila in pendientes), start=0)
        self.resumen.setText(
            f"{len(pendientes)} trabajos con saldo · pendiente por cobrar: {pesos(total)}"
        )
        self.destino.setText("Elige un trabajo de la lista.")
        self._ver_ingresos()

    def _al_seleccionar(self) -> None:
        cotizacion_id = comun.seleccionado(self.tabla)
        if cotizacion_id is None:
            return
        fila = self.tabla.currentRow()
        cliente = self.tabla.item(fila, 0).text()
        numero = self.tabla.item(fila, 1).text()
        saldo = self.tabla.item(fila, 6).text()
        self.destino.setText(f"Abono a la cotización {numero} de {cliente} · saldo {saldo}")

    # --- acciones ---

    def _registrar(self) -> None:
        cotizacion_id = comun.seleccionado(self.tabla)
        if cotizacion_id is None:
            comun.aviso(self, "Elige primero el trabajo al que se le abona.")
            return

        try:
            monto = comun.a_decimal(self.monto.text(), "el monto")
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        try:
            with sesion_de_trabajo() as sesion:
                cotizacion = cotizaciones.obtener(sesion, int(cotizacion_id))
                cotizaciones.registrar_pago(
                    sesion,
                    cotizacion,
                    monto,
                    medio=self.medio.currentData(),
                    fecha=_fecha(self.fecha_abono),
                    nota=self.nota.text(),
                )
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.monto.clear()
        self.nota.clear()
        self.recargar()

    def _ver_ingresos(self) -> None:
        desde, hasta = _fecha(self.desde), _fecha(self.hasta)
        if desde > hasta:
            comun.aviso(self, "La fecha inicial es posterior a la final.")
            return

        with sesion_de_trabajo() as sesion:
            pagos, total = cotizaciones.ingresos(sesion, desde, hasta)
            reparto = caja.ingresos_por_medio(pagos)
            filas = [
                [
                    fecha_corta(pago.fecha),
                    pago.cotizacion.cliente.nombre,
                    pago.cotizacion.referencia,
                    ETIQUETA_MEDIO[MedioPago(pago.medio)],
                    comun.celda(pesos(pago.monto), derecha=True),
                ]
                for pago in pagos
            ]

        comun.llenar(self.tabla_ingresos, filas)
        comun.llenar(
            self.tabla_medios,
            [
                [
                    ETIQUETA_MEDIO[medio],
                    comun.celda(pesos(monto), derecha=True),
                    comun.celda(f"{monto / total * 100:.0f} %" if total else "—", derecha=True),
                ]
                for medio, monto in reparto.items()
            ],
        )

        dias = (hasta - desde).days + 1
        self.total_ingresos.setText(f"{len(filas)} abonos en {dias} días · {pesos(total)}")
