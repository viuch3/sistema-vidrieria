"""Pantalla del cotizador: donde se atiende al cliente.

Todo lo que se escriba aquí tiene que poder hacerse en menos de dos minutos, así que
no hay más pasos que elegir cliente, elegir producto, escribir medidas y agregar.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vidrieria.core.formato import cantidad, pesos
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.reports import cotizacion as pdf_cotizacion
from vidrieria.reports import taller as pdf_taller
from vidrieria.services import clientes, cotizaciones, maestros, parametros
from vidrieria.services.cotizaciones import Renglon
from vidrieria.ui import comun


class DialogoCliente(QDialog):
    """Alta rápida de cliente, sin salir del cotizador."""

    def __init__(self, padre: QWidget | None = None) -> None:
        super().__init__(padre)
        self.setWindowTitle("Nuevo cliente")

        self.nombre = QLineEdit()
        self.telefono = QLineEdit()
        self.direccion = QLineEdit()
        self.documento = QLineEdit()

        formulario = QFormLayout()
        formulario.addRow("Nombre", self.nombre)
        formulario.addRow("Teléfono", self.telefono)
        formulario.addRow("Dirección", self.direccion)
        formulario.addRow("Documento", self.documento)

        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)

        disposicion = QVBoxLayout(self)
        disposicion.addLayout(formulario)
        disposicion.addWidget(botones)


class PanelCotizador(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._renglones: list[dict] = []
        self._variables_por_producto: dict[int, list[dict]] = {}
        self._campos_variables: dict[str, QLineEdit] = {}
        self._cotizacion_id: int | None = None
        self._numero: int | None = None

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(self._caja_cliente())
        disposicion.addWidget(self._caja_renglon())
        disposicion.addWidget(self._caja_presupuesto(), 1)

        self.recargar()

    # --- construcción ---

    def _caja_cliente(self) -> QGroupBox:
        self.cliente = QComboBox()
        self.cliente.setMinimumWidth(260)
        nuevo = QPushButton("Nuevo cliente")
        nuevo.clicked.connect(self._nuevo_cliente)

        self.direccion_obra = QLineEdit()
        self.notas = QLineEdit()

        arriba = QHBoxLayout()
        arriba.addWidget(QLabel("Cliente"))
        arriba.addWidget(self.cliente)
        arriba.addWidget(nuevo)
        arriba.addSpacing(16)
        arriba.addWidget(QLabel("Dirección de obra"))
        arriba.addWidget(self.direccion_obra, 1)

        abajo = QHBoxLayout()
        abajo.addWidget(QLabel("Notas"))
        abajo.addWidget(self.notas, 1)

        caja = QGroupBox("Para quién")
        contenido = QVBoxLayout(caja)
        contenido.addLayout(arriba)
        contenido.addLayout(abajo)
        return caja

    def _caja_renglon(self) -> QGroupBox:
        self.producto = QComboBox()
        self.producto.setMinimumWidth(240)
        self.producto.currentIndexChanged.connect(lambda *_: self._pintar_variables())

        self.ancho = QLineEdit()
        self.alto = QLineEdit()
        self.unidades = QLineEdit("1")
        for campo, pista in ((self.ancho, "1.20"), (self.alto, "1.50"), (self.unidades, "1")):
            campo.setPlaceholderText(pista)
            campo.setMaximumWidth(90)
            campo.returnPressed.connect(self._agregar)

        self.variables = QFormLayout()

        agregar = QPushButton("Agregar al presupuesto")
        agregar.setObjectName("primario")
        agregar.clicked.connect(self._agregar)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Producto"))
        fila.addWidget(self.producto)
        fila.addWidget(QLabel("Ancho (m)"))
        fila.addWidget(self.ancho)
        fila.addWidget(QLabel("Alto (m)"))
        fila.addWidget(self.alto)
        fila.addWidget(QLabel("Cantidad"))
        fila.addWidget(self.unidades)
        fila.addLayout(self.variables)
        fila.addStretch(1)
        fila.addWidget(agregar)

        caja = QGroupBox("Qué se cotiza")
        contenido = QVBoxLayout(caja)
        contenido.addLayout(fila)
        return caja

    def _caja_presupuesto(self) -> QGroupBox:
        self.tabla = comun.tabla(
            ["Producto", "Medidas", "Detalle", "Cant.", "Valor unitario", "Total"],
            estirar=(0, 2),
        )

        quitar = QPushButton("Quitar renglón")
        quitar.clicked.connect(self._quitar)
        self.boton_guardar = QPushButton("Guardar cotización")
        self.boton_guardar.setObjectName("primario")
        self.boton_guardar.clicked.connect(self._guardar)
        self.boton_pdf = QPushButton("PDF para el cliente")
        self.boton_pdf.clicked.connect(lambda: self._generar_pdf("cliente"))
        self.boton_taller = QPushButton("Orden de taller")
        self.boton_taller.clicked.connect(lambda: self._generar_pdf("taller"))
        nueva = QPushButton("Empezar otra")
        nueva.clicked.connect(self.limpiar)

        self._habilitar_documentos(False)

        self.total = QLabel("Total: $ 0")
        self.total.setObjectName("cifraGrande")

        botones = QHBoxLayout()
        botones.addWidget(quitar)
        botones.addStretch(1)
        botones.addWidget(self.total)
        botones.addStretch(1)
        botones.addWidget(nueva)
        botones.addWidget(self.boton_guardar)
        botones.addWidget(self.boton_pdf)
        botones.addWidget(self.boton_taller)

        caja = QGroupBox("Presupuesto")
        contenido = QVBoxLayout(caja)
        contenido.addWidget(self.tabla, 1)
        contenido.addLayout(botones)
        return caja

    # --- datos ---

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            lista_clientes = [(c.id, c.nombre) for c in clientes.listar(sesion)]
            productos = []
            for producto in maestros.listar_productos(sesion):
                productos.append((producto.id, producto.nombre))
                self._variables_por_producto[producto.id] = [
                    {
                        "nombre": v.nombre,
                        "etiqueta": v.etiqueta,
                        "defecto": v.valor_por_defecto,
                    }
                    for v in producto.variables
                ]

        anterior_cliente = self.cliente.currentData()
        self.cliente.clear()
        for cliente_id, nombre in lista_clientes:
            self.cliente.addItem(nombre, cliente_id)
        if anterior_cliente is not None:
            self.cliente.setCurrentIndex(max(0, self.cliente.findData(anterior_cliente)))

        anterior_producto = self.producto.currentData()
        self.producto.clear()
        for producto_id, nombre in productos:
            self.producto.addItem(nombre, producto_id)
        if anterior_producto is not None:
            self.producto.setCurrentIndex(max(0, self.producto.findData(anterior_producto)))

        self._pintar_variables()

    def _pintar_variables(self) -> None:
        while self.variables.count():
            elemento = self.variables.takeAt(0)
            widget = elemento.widget()
            if widget is not None:
                widget.deleteLater()

        self._campos_variables = {}
        producto_id = self.producto.currentData()
        if producto_id is None:
            return

        for variable in self._variables_por_producto.get(int(producto_id), []):
            campo = QLineEdit(str(variable["defecto"]))
            campo.setMaximumWidth(70)
            campo.returnPressed.connect(self._agregar)
            self._campos_variables[variable["nombre"]] = campo
            self.variables.addRow(variable["etiqueta"], campo)

    def _habilitar_documentos(self, permitido: bool) -> None:
        self.boton_pdf.setEnabled(permitido)
        self.boton_taller.setEnabled(permitido)

    def limpiar(self) -> None:
        self._renglones = []
        self._cotizacion_id = None
        self.direccion_obra.clear()
        self.notas.clear()
        self.ancho.clear()
        self.alto.clear()
        self.unidades.setText("1")
        self.boton_guardar.setEnabled(True)
        self._habilitar_documentos(False)
        self._pintar()

    # --- acciones ---

    def _nuevo_cliente(self) -> None:
        diálogo = DialogoCliente(self)
        if diálogo.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            with sesion_de_trabajo() as sesion:
                creado = clientes.crear(
                    sesion,
                    diálogo.nombre.text(),
                    telefono=diálogo.telefono.text(),
                    direccion=diálogo.direccion.text(),
                    documento=diálogo.documento.text(),
                )
                nuevo_id = creado.id
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.recargar()
        self.cliente.setCurrentIndex(max(0, self.cliente.findData(nuevo_id)))

    def _agregar(self) -> None:
        producto_id = self.producto.currentData()
        if producto_id is None:
            comun.aviso(self, "No hay productos configurados todavía.")
            return

        try:
            renglon = Renglon(
                producto_id=int(producto_id),
                ancho=comun.a_medida(self.ancho.text(), "el ancho"),
                alto=comun.a_medida(self.alto.text(), "el alto"),
                cantidad=comun.a_medida(self.unidades.text() or "1", "la cantidad"),
                variables={
                    nombre: comun.a_medida(campo.text(), nombre)
                    for nombre, campo in self._campos_variables.items()
                },
            )
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        try:
            with sesion_de_trabajo() as sesion:
                calculo = cotizaciones.simular(sesion, renglon)
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self._renglones.append(
            {
                "renglon": renglon,
                "producto": self.producto.currentText(),
                "total": calculo.resultado.total,
            }
        )
        self.ancho.clear()
        self.alto.clear()
        self.ancho.setFocus()
        self._marcar_sin_guardar()
        self._pintar()

    def _quitar(self) -> None:
        posicion = comun.seleccionado(self.tabla)
        if posicion is None:
            return
        del self._renglones[int(posicion)]
        self._marcar_sin_guardar()
        self._pintar()

    def _marcar_sin_guardar(self) -> None:
        """Si se cambian los renglones, lo guardado deja de corresponder."""
        self._cotizacion_id = None
        self.boton_guardar.setEnabled(True)
        self._habilitar_documentos(False)

    def _pintar(self) -> None:
        filas = []
        for posicion, dato in enumerate(self._renglones):
            renglon: Renglon = dato["renglon"]
            detalle = ", ".join(f"{k}: {cantidad(v)}" for k, v in renglon.variables.items())
            unitario = Decimal(dato["total"]) / Decimal(str(renglon.cantidad))
            filas.append(
                [
                    comun.celda(dato["producto"], dato=posicion),
                    f"{renglon.ancho} × {renglon.alto} m",
                    detalle,
                    comun.celda(cantidad(renglon.cantidad), derecha=True),
                    comun.celda(pesos(unitario), derecha=True),
                    comun.celda(pesos(dato["total"]), derecha=True),
                ]
            )
        comun.llenar(self.tabla, filas)

        total = sum((Decimal(d["total"]) for d in self._renglones), Decimal("0"))
        self.total.setText(f"Total: {pesos(total)}")

    def _guardar(self) -> None:
        if not self._renglones:
            comun.aviso(self, "Agrega al menos un renglón.")
            return
        cliente_id = self.cliente.currentData()
        if cliente_id is None:
            comun.aviso(self, "Elige un cliente.")
            return

        try:
            with sesion_de_trabajo() as sesion:
                cotizacion = cotizaciones.crear(
                    sesion,
                    int(cliente_id),
                    [dato["renglon"] for dato in self._renglones],
                    direccion_obra=self.direccion_obra.text(),
                    notas=self.notas.text(),
                )
                self._cotizacion_id = cotizacion.id
                self._numero = numero = cotizacion.numero
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.boton_guardar.setEnabled(False)
        self._habilitar_documentos(True)
        comun.informar(self, f"Cotización N.º {numero} guardada.")

    def _generar_pdf(self, cual: str) -> None:
        if self._cotizacion_id is None:
            comun.aviso(self, "Primero guarda la cotización.")
            return

        # El diálogo de archivo se abre ANTES de tocar la base: dejar una transacción
        # abierta mientras el usuario piensa dónde guardar bloquea la aplicación.
        nombre = (
            f"Cotizacion-{self._numero}.pdf"
            if cual == "cliente"
            else f"Orden-taller-{self._numero}.pdf"
        )
        destino, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF", str(Path.home() / "Desktop" / nombre), "PDF (*.pdf)"
        )
        if not destino:
            return

        try:
            with sesion_de_trabajo() as sesion:
                cotizacion = cotizaciones.obtener(sesion, self._cotizacion_id)
                negocio = parametros.leer_todos(sesion)
                modulo = pdf_cotizacion if cual == "cliente" else pdf_taller
                ruta = modulo.generar(cotizacion, negocio, Path(destino))
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        comun.informar(self, f"Guardado en {ruta}")
