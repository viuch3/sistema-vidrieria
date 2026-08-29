"""Pantalla de gastos: en qué se va la plata.

La cartera dice quién debe. Esto dice en qué se gastó. Juntas dan la cifra que el
dueño mira el sábado: si entró más de lo que salió.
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
from vidrieria.core.tipos import (
    ETIQUETA_CATEGORIA,
    ETIQUETA_MEDIO,
    CategoriaGasto,
    MedioPago,
)
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import caja, gastos, maestros
from vidrieria.ui import comun


def _fecha(widget: QDateEdit) -> date:
    return widget.date().toPython()


class PanelGastos(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._materiales: list[tuple[int, str]] = []

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(self._caja_registro())
        disposicion.addWidget(self._caja_periodo())
        disposicion.addWidget(self._caja_lista(), 1)

        self.recargar()

    # --- construcción ---

    def _caja_registro(self) -> QGroupBox:
        self.fecha = QDateEdit(QDate.currentDate())
        self.fecha.setCalendarPopup(True)

        self.categoria = QComboBox()
        for valor, etiqueta in ETIQUETA_CATEGORIA.items():
            self.categoria.addItem(etiqueta, str(valor))
        self.categoria.currentIndexChanged.connect(lambda *_: self._ajustar_material())

        self.descripcion = QLineEdit()
        self.descripcion.setPlaceholderText("Compra de perfilería")
        self.proveedor = QLineEdit()
        self.proveedor.setPlaceholderText("proveedor (opcional)")
        self.monto = QLineEdit()
        self.monto.setPlaceholderText("450.000")
        self.monto.setMaximumWidth(130)
        self.monto.returnPressed.connect(self._registrar)

        self.medio = QComboBox()
        for valor, etiqueta in ETIQUETA_MEDIO.items():
            self.medio.addItem(etiqueta, str(valor))

        self.material = QComboBox()
        self.material.setMinimumWidth(200)

        registrar = QPushButton("Registrar gasto")
        registrar.setObjectName("primario")
        registrar.clicked.connect(self._registrar)

        primera = QHBoxLayout()
        primera.addWidget(QLabel("Fecha"))
        primera.addWidget(self.fecha)
        primera.addWidget(QLabel("En qué"))
        primera.addWidget(self.categoria)
        primera.addWidget(QLabel("Descripción"))
        primera.addWidget(self.descripcion, 1)

        segunda = QHBoxLayout()
        segunda.addWidget(QLabel("Proveedor"))
        segunda.addWidget(self.proveedor, 1)
        self.etiqueta_material = QLabel("Material")
        segunda.addWidget(self.etiqueta_material)
        segunda.addWidget(self.material)
        segunda.addWidget(QLabel("Medio"))
        segunda.addWidget(self.medio)
        segunda.addWidget(QLabel("Monto"))
        segunda.addWidget(self.monto)
        segunda.addWidget(registrar)

        caja_registro = QGroupBox("Registrar un gasto")
        contenido = QVBoxLayout(caja_registro)
        contenido.addLayout(primera)
        contenido.addLayout(segunda)
        return caja_registro

    def _caja_periodo(self) -> QGroupBox:
        hoy = QDate.currentDate()
        self.desde = QDateEdit(hoy.addDays(-30))
        self.hasta = QDateEdit(hoy)
        for campo in (self.desde, self.hasta):
            campo.setCalendarPopup(True)

        ver = QPushButton("Ver")
        ver.clicked.connect(self.recargar)

        self.entradas = QLabel("")
        self.salidas = QLabel("")
        self.diferencia = QLabel("")
        self.entradas.setObjectName("cifraBuena")
        self.salidas.setObjectName("cifraMala")
        self.diferencia.setObjectName("cifraGrande")

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Desde"))
        fila.addWidget(self.desde)
        fila.addWidget(QLabel("Hasta"))
        fila.addWidget(self.hasta)
        fila.addWidget(ver)
        fila.addStretch(1)
        fila.addWidget(self.entradas)
        fila.addSpacing(20)
        fila.addWidget(self.salidas)
        fila.addSpacing(20)
        fila.addWidget(self.diferencia)

        caja_periodo = QGroupBox("Resumen del periodo")
        contenido = QVBoxLayout(caja_periodo)
        contenido.addLayout(fila)

        self.tabla_reparto = comun.tabla(["En qué se fue", "Monto", "Parte"], estirar=(0,))
        self.tabla_reparto.setMaximumHeight(170)
        contenido.addWidget(self.tabla_reparto)
        return caja_periodo

    def _caja_lista(self) -> QGroupBox:
        self.tabla = comun.tabla(
            ["Fecha", "En qué", "Descripción", "Proveedor", "Material", "Medio", "Monto"],
            estirar=(2, 3),
        )

        borrar = QPushButton("Borrar el seleccionado")
        borrar.clicked.connect(self._borrar)

        pie = QHBoxLayout()
        pie.addStretch(1)
        pie.addWidget(borrar)

        caja_lista = QGroupBox("Gastos del periodo")
        contenido = QVBoxLayout(caja_lista)
        contenido.addWidget(self.tabla)
        contenido.addLayout(pie)
        return caja_lista

    def _ajustar_material(self) -> None:
        """El material solo tiene sentido cuando el gasto es de materiales."""
        es_material = self.categoria.currentData() == str(CategoriaGasto.MATERIALES)
        self.material.setVisible(es_material)
        self.etiqueta_material.setVisible(es_material)

    # --- datos ---

    def recargar(self) -> None:
        desde, hasta = _fecha(self.desde), _fecha(self.hasta)
        if desde > hasta:
            comun.aviso(self, "La fecha inicial es posterior a la final.")
            return

        with sesion_de_trabajo() as sesion:
            self._materiales = [
                (material.id, material.nombre) for material in maestros.listar_materiales(sesion)
            ]
            resumen = caja.resumen(sesion, desde, hasta)
            filas = [
                (
                    gasto.id,
                    fecha_corta(gasto.fecha),
                    ETIQUETA_CATEGORIA[CategoriaGasto(gasto.categoria)],
                    gasto.descripcion,
                    gasto.proveedor or "",
                    gasto.material.nombre if gasto.material else "",
                    ETIQUETA_MEDIO[MedioPago(gasto.medio)],
                    gasto.monto,
                )
                for gasto in gastos.listar(sesion, desde, hasta)
            ]

        anterior = self.material.currentData()
        self.material.clear()
        self.material.addItem("(ninguno)", None)
        for material_id, nombre in self._materiales:
            self.material.addItem(nombre, material_id)
        if anterior is not None:
            self.material.setCurrentIndex(max(0, self.material.findData(anterior)))
        self._ajustar_material()

        comun.llenar(
            self.tabla,
            [
                [
                    comun.celda(fila[1], dato=fila[0]),
                    *fila[2:7],
                    comun.celda(pesos(fila[7]), derecha=True),
                ]
                for fila in filas
            ],
        )

        self.entradas.setText(f"Entró  {pesos(resumen.ingresos)}")
        self.salidas.setText(f"Salió  {pesos(resumen.egresos)}")
        signo = "" if resumen.diferencia < 0 else "+"
        self.diferencia.setText(f"Diferencia  {signo}{pesos(resumen.diferencia)}")
        self._pintar_reparto(resumen)

    def _pintar_reparto(self, resumen: caja.Resumen) -> None:
        filas: list[list[object]] = []
        total = resumen.egresos

        for categoria, monto in resumen.egresos_por_categoria.items():
            parte = f"{monto / total * 100:.0f} %" if total else "—"
            filas.append(
                [
                    ETIQUETA_CATEGORIA[categoria],
                    comun.celda(pesos(monto), derecha=True),
                    comun.celda(parte, derecha=True),
                ]
            )

        # El detalle por material va debajo, indentado: es un desglose de la fila
        # «Materiales», no una categoría más.
        for nombre, monto in resumen.egresos_por_material.items():
            filas.append(
                [f"      · {nombre}", comun.celda(pesos(monto), derecha=True), ""]
            )

        comun.llenar(self.tabla_reparto, filas)

    # --- acciones ---

    def _registrar(self) -> None:
        try:
            monto = comun.a_decimal(self.monto.text(), "el monto")
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        material_id = self.material.currentData()
        if self.categoria.currentData() != str(CategoriaGasto.MATERIALES):
            material_id = None

        try:
            with sesion_de_trabajo() as sesion:
                gastos.registrar(
                    sesion,
                    self.descripcion.text(),
                    monto,
                    categoria=self.categoria.currentData(),
                    fecha=_fecha(self.fecha),
                    medio=self.medio.currentData(),
                    proveedor=self.proveedor.text(),
                    material_id=material_id,
                )
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.descripcion.clear()
        self.proveedor.clear()
        self.monto.clear()
        self.recargar()

    def _borrar(self) -> None:
        gasto_id = comun.seleccionado(self.tabla)
        if gasto_id is None:
            comun.aviso(self, "Elige primero el gasto que quieres borrar.")
            return
        if not comun.confirmar(self, "¿Borrar este gasto?"):
            return

        try:
            with sesion_de_trabajo() as sesion:
                gastos.eliminar(sesion, gastos.obtener(sesion, int(gasto_id)))
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.recargar()
