"""Pantalla de parámetros: las reglas del negocio, sin tocar código.

Los porcentajes se escriben como fracción (0,19 es 19 %) porque así entran directo
al cálculo. La pantalla lo dice al lado de cada campo.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import parametros
from vidrieria.ui import comun

NUMEROS = (
    ("margen_pct", "Margen sobre el costo", "0,35 = se gana el 35 % sobre lo que cuesta"),
    ("iva_pct", "IVA", "0,19 = 19 %. Poner 0 para no cobrarlo"),
    ("desperdicio_pct", "Desperdicio general", "0,10 = 10 %. Cada material puede tener el suyo"),
    ("anticipo_pct", "Anticipo mínimo", "0,50 = la mitad. Sin esto no se manda a producción"),
    ("vigencia_dias", "Vigencia de la cotización", "en días"),
)

NEGOCIO = (
    ("negocio_nombre", "Nombre del negocio"),
    ("negocio_nit", "NIT o cédula"),
    ("negocio_telefono", "Teléfono"),
    ("negocio_direccion", "Dirección"),
)


class PanelParametros(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.campos: dict[str, QLineEdit] = {}

        calculo = QFormLayout()
        for clave, etiqueta, ayuda in NUMEROS:
            campo = QLineEdit()
            campo.setMaximumWidth(140)
            self.campos[clave] = campo

            fila = QHBoxLayout()
            fila.addWidget(campo)
            pista = QLabel(ayuda)
            pista.setObjectName("pista")
            fila.addWidget(pista, 1)
            calculo.addRow(etiqueta, fila)

        caja_calculo = QGroupBox("Cómo se calculan los precios")
        caja_calculo.setLayout(calculo)

        datos = QFormLayout()
        for clave, etiqueta in NEGOCIO:
            campo = QLineEdit()
            self.campos[clave] = campo
            datos.addRow(etiqueta, campo)

        self.condiciones = QTextEdit()
        self.condiciones.setMaximumHeight(80)
        datos.addRow("Condiciones del PDF", self.condiciones)

        caja_datos = QGroupBox("Datos que salen en los documentos")
        caja_datos.setLayout(datos)

        guardar = QPushButton("Guardar cambios")
        guardar.setObjectName("primario")
        guardar.clicked.connect(self._guardar)

        botones = QHBoxLayout()
        botones.addStretch(1)
        botones.addWidget(guardar)

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(caja_calculo)
        disposicion.addWidget(caja_datos)
        disposicion.addLayout(botones)
        disposicion.addStretch(1)

        self.recargar()

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            parametros.asegurar(sesion)
            valores = parametros.leer_todos(sesion)

        for clave, campo in self.campos.items():
            campo.setText(valores.get(clave, ""))
        self.condiciones.setPlainText(valores.get("condiciones", ""))

    def _guardar(self) -> None:
        try:
            with sesion_de_trabajo() as sesion:
                for clave, campo in self.campos.items():
                    parametros.guardar(sesion, clave, campo.text())
                parametros.guardar(sesion, "condiciones", self.condiciones.toPlainText())
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        comun.informar(self, "Parámetros guardados.")
        self.recargar()
