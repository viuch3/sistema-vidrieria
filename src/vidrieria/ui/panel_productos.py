"""Pantalla de productos y recetas: el corazón del sistema.

Aquí el vidriero define qué vende y cómo se calcula. El sistema no trae productos de
fábrica; esta pantalla es la que hay que mostrarle primero, porque es la que demuestra
que el programa se adapta a su forma de cotizar y no al revés.

El botón «Calcular» de abajo prueba la receta recién escrita sin guardar ninguna
cotización: es la manera de convencerlo comparando contra su cuaderno.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from vidrieria.core.formato import cantidad, pesos
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import cotizaciones, maestros
from vidrieria.services.cotizaciones import Renglon
from vidrieria.services.maestros import LineaNueva, VariableNueva
from vidrieria.ui import comun

AYUDA_FORMULA = (
    "Se puede usar: ancho, alto, las variables del producto, + − × ÷ paréntesis, "
    "y las funciones techo(), piso(), redondear(), minimo(), maximo(). "
    "Ejemplos: 2 * (ancho + alto) · ancho * alto · 2 * naves · maximo(ancho * alto, 0.5)"
)


class PanelProductos(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._producto_id: int | None = None
        self._variables: list[dict] = []
        self._receta: list[dict] = []
        self._materiales: list[tuple[int, str, str]] = []
        self._campos_prueba: dict[str, QLineEdit] = {}

        division = QSplitter(Qt.Orientation.Horizontal)
        division.addWidget(self._lado_izquierdo())
        division.addWidget(self._lado_derecho())
        division.setStretchFactor(0, 1)
        division.setStretchFactor(1, 3)

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(division)

        self.recargar()

    # --- construcción ---

    def _lado_izquierdo(self) -> QWidget:
        self.lista = QListWidget()
        self.lista.currentItemChanged.connect(lambda *_: self._al_seleccionar())

        nuevo = QPushButton("Nuevo producto")
        nuevo.clicked.connect(self.limpiar)

        caja = QWidget()
        contenido = QVBoxLayout(caja)
        contenido.addWidget(QLabel("Productos"))
        contenido.addWidget(self.lista, 1)
        contenido.addWidget(nuevo)
        return caja

    def _lado_derecho(self) -> QWidget:
        self.nombre = QLineEdit()
        self.descripcion = QLineEdit()
        self.margen = QLineEdit()
        self.margen.setPlaceholderText("vacío = usar el margen general")

        ficha = QFormLayout()
        ficha.addRow("Nombre", self.nombre)
        ficha.addRow("Descripción", self.descripcion)
        ficha.addRow("Margen propio", self.margen)
        caja_ficha = QGroupBox("Producto")
        caja_ficha.setLayout(ficha)

        contenedor = QWidget()
        contenido = QVBoxLayout(contenedor)
        contenido.addWidget(caja_ficha)
        contenido.addWidget(self._caja_variables())
        contenido.addWidget(self._caja_receta())

        guardar = QPushButton("Guardar producto")
        guardar.setObjectName("primario")
        guardar.clicked.connect(self._guardar)
        fila = QHBoxLayout()
        fila.addStretch(1)
        fila.addWidget(guardar)
        contenido.addLayout(fila)

        contenido.addWidget(self._caja_prueba())
        contenido.addStretch(1)

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(contenedor)
        return area

    def _caja_variables(self) -> QGroupBox:
        self.tabla_variables = comun.tabla(
            ["Variable", "Cómo se pregunta", "Por defecto", "Mín", "Máx"], estirar=(0, 1)
        )
        self.tabla_variables.setMaximumHeight(140)

        self.var_nombre = QLineEdit()
        self.var_nombre.setPlaceholderText("naves")
        self.var_etiqueta = QLineEdit()
        self.var_etiqueta.setPlaceholderText("Número de naves")
        self.var_defecto = QLineEdit()
        self.var_defecto.setPlaceholderText("2")
        self.var_minimo = QLineEdit()
        self.var_maximo = QLineEdit()
        for campo in (self.var_defecto, self.var_minimo, self.var_maximo):
            campo.setMaximumWidth(70)

        agregar = QPushButton("Agregar")
        agregar.clicked.connect(self._agregar_variable)
        quitar = QPushButton("Quitar")
        quitar.clicked.connect(self._quitar_variable)

        fila = QHBoxLayout()
        for etiqueta, campo in (
            ("Variable", self.var_nombre),
            ("Cómo se pregunta", self.var_etiqueta),
            ("Por defecto", self.var_defecto),
            ("Mín", self.var_minimo),
            ("Máx", self.var_maximo),
        ):
            fila.addWidget(QLabel(etiqueta))
            fila.addWidget(campo)
        fila.addWidget(agregar)
        fila.addWidget(quitar)

        caja = QGroupBox("Datos que pide este producto, además de ancho y alto")
        contenido = QVBoxLayout(caja)
        contenido.addWidget(self.tabla_variables)
        contenido.addLayout(fila)
        return caja

    def _caja_receta(self) -> QGroupBox:
        self.tabla_receta = comun.tabla(["Material", "Fórmula", "Nota"], estirar=(0, 1, 2))
        self.tabla_receta.setMinimumHeight(160)

        self.rec_material = QComboBox()
        self.rec_formula = QLineEdit()
        self.rec_formula.setPlaceholderText("2 * (ancho + alto)")
        self.rec_nota = QLineEdit()
        self.rec_nota.setPlaceholderText("nota para el taller (opcional)")

        agregar = QPushButton("Agregar")
        agregar.clicked.connect(self._agregar_linea)
        quitar = QPushButton("Quitar")
        quitar.clicked.connect(self._quitar_linea)

        fila = QHBoxLayout()
        fila.addWidget(self.rec_material, 2)
        fila.addWidget(self.rec_formula, 3)
        fila.addWidget(self.rec_nota, 2)
        fila.addWidget(agregar)
        fila.addWidget(quitar)

        ayuda = QLabel(AYUDA_FORMULA)
        ayuda.setWordWrap(True)
        ayuda.setObjectName("pista")

        caja = QGroupBox("Receta: cuánto consume una unidad de este producto")
        contenido = QVBoxLayout(caja)
        contenido.addWidget(self.tabla_receta)
        contenido.addLayout(fila)
        contenido.addWidget(ayuda)
        return caja

    def _caja_prueba(self) -> QGroupBox:
        self.prueba_ancho = QLineEdit("1.20")
        self.prueba_alto = QLineEdit("1.50")
        self.prueba_cantidad = QLineEdit("1")
        for campo in (self.prueba_ancho, self.prueba_alto, self.prueba_cantidad):
            campo.setMaximumWidth(90)

        self.prueba_variables = QFormLayout()

        calcular = QPushButton("Calcular")
        calcular.setObjectName("primario")
        calcular.clicked.connect(self._probar)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Ancho (m)"))
        fila.addWidget(self.prueba_ancho)
        fila.addWidget(QLabel("Alto (m)"))
        fila.addWidget(self.prueba_alto)
        fila.addWidget(QLabel("Cantidad"))
        fila.addWidget(self.prueba_cantidad)
        fila.addLayout(self.prueba_variables)
        fila.addStretch(1)
        fila.addWidget(calcular)

        self.tabla_prueba = comun.tabla(
            ["Material", "Cantidad", "Unidad", "Precio", "Costo"], estirar=0
        )
        self.tabla_prueba.setMinimumHeight(230)

        self.resultado = QLabel("Guarda el producto y pulsa Calcular.")
        self.resultado.setObjectName("cifraGrande")

        caja = QGroupBox("Probar la receta (no guarda nada)")
        contenido = QVBoxLayout(caja)
        contenido.addLayout(fila)
        contenido.addWidget(self.tabla_prueba)
        contenido.addWidget(self.resultado)
        return caja

    # --- datos ---

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            self._materiales = [
                (material.id, material.nombre, str(material.unidad))
                for material in maestros.listar_materiales(sesion)
            ]
            productos = [
                (producto.id, producto.nombre, producto.activo)
                for producto in maestros.listar_productos(sesion, incluir_inactivos=True)
            ]

        self.rec_material.clear()
        for material_id, nombre, unidad in self._materiales:
            self.rec_material.addItem(f"{nombre}  ({unidad})", material_id)

        self.lista.blockSignals(True)
        self.lista.clear()
        for producto_id, nombre, activo in productos:
            item = QListWidgetItem(nombre if activo else f"{nombre} (inactivo)")
            item.setData(comun.DATO, producto_id)
            self.lista.addItem(item)
        self.lista.blockSignals(False)

    def limpiar(self) -> None:
        self._producto_id = None
        self._variables = []
        self._receta = []
        self.lista.clearSelection()
        self.nombre.clear()
        self.descripcion.clear()
        self.margen.clear()
        self._pintar_variables()
        self._pintar_receta()
        self.resultado.setText("Guarda el producto y pulsa Calcular.")
        comun.llenar(self.tabla_prueba, [])
        self.nombre.setFocus()

    def _al_seleccionar(self) -> None:
        item = self.lista.currentItem()
        if item is None:
            return
        producto_id = int(item.data(comun.DATO))

        with sesion_de_trabajo() as sesion:
            producto = maestros.obtener_producto(sesion, producto_id)
            self._producto_id = producto.id
            self.nombre.setText(producto.nombre)
            self.descripcion.setText(producto.descripcion or "")
            self.margen.setText("" if producto.margen_pct is None else str(producto.margen_pct))
            self._variables = [
                {
                    "nombre": variable.nombre,
                    "etiqueta": variable.etiqueta,
                    "defecto": variable.valor_por_defecto,
                    "minimo": variable.minimo,
                    "maximo": variable.maximo,
                }
                for variable in producto.variables
            ]
            self._receta = [
                {
                    "material_id": linea.material_id,
                    "material": linea.material.nombre,
                    "formula": linea.formula,
                    "nota": linea.nota or "",
                }
                for linea in producto.receta
            ]

        self._pintar_variables()
        self._pintar_receta()

    def _pintar_variables(self) -> None:
        comun.llenar(
            self.tabla_variables,
            [
                [
                    comun.celda(v["nombre"], dato=posicion),
                    v["etiqueta"],
                    cantidad(v["defecto"]),
                    "" if v["minimo"] is None else cantidad(v["minimo"]),
                    "" if v["maximo"] is None else cantidad(v["maximo"]),
                ]
                for posicion, v in enumerate(self._variables)
            ],
        )
        self._pintar_campos_de_prueba()

    def _pintar_receta(self) -> None:
        comun.llenar(
            self.tabla_receta,
            [
                [
                    comun.celda(linea["material"], dato=posicion),
                    linea["formula"],
                    linea["nota"],
                ]
                for posicion, linea in enumerate(self._receta)
            ],
        )

    def _pintar_campos_de_prueba(self) -> None:
        while self.prueba_variables.count():
            elemento = self.prueba_variables.takeAt(0)
            widget = elemento.widget()
            if widget is not None:
                widget.deleteLater()

        self._campos_prueba = {}
        for variable in self._variables:
            campo = QLineEdit(str(variable["defecto"]))
            campo.setMaximumWidth(70)
            self._campos_prueba[variable["nombre"]] = campo
            self.prueba_variables.addRow(variable["etiqueta"], campo)

    # --- acciones ---

    def _agregar_variable(self) -> None:
        try:
            defecto = comun.a_medida(self.var_defecto.text() or "1", "el valor por defecto")
            minimo = comun.a_decimal(self.var_minimo.text(), "el mínimo", obligatorio=False)
            maximo = comun.a_decimal(self.var_maximo.text(), "el máximo", obligatorio=False)
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        nombre = self.var_nombre.text().strip()
        if not nombre:
            comun.aviso(self, "La variable necesita un nombre.")
            return

        self._variables.append(
            {
                "nombre": nombre,
                "etiqueta": self.var_etiqueta.text().strip() or nombre,
                "defecto": defecto,
                "minimo": minimo,
                "maximo": maximo,
            }
        )
        self.var_nombre.clear()
        self.var_etiqueta.clear()
        self._pintar_variables()

    def _quitar_variable(self) -> None:
        posicion = comun.seleccionado(self.tabla_variables)
        if posicion is None:
            return
        del self._variables[int(posicion)]
        self._pintar_variables()

    def _agregar_linea(self) -> None:
        material_id = self.rec_material.currentData()
        if material_id is None:
            comun.aviso(self, "No hay materiales cargados todavía.")
            return
        formula = self.rec_formula.text().strip()
        if not formula:
            comun.aviso(self, "Escribe la fórmula de consumo.")
            return

        self._receta.append(
            {
                "material_id": int(material_id),
                "material": self.rec_material.currentText().split("  (")[0],
                "formula": formula,
                "nota": self.rec_nota.text().strip(),
            }
        )
        self.rec_formula.clear()
        self.rec_nota.clear()
        self._pintar_receta()

    def _quitar_linea(self) -> None:
        posicion = comun.seleccionado(self.tabla_receta)
        if posicion is None:
            return
        del self._receta[int(posicion)]
        self._pintar_receta()

    def _guardar(self) -> None:
        if not self._receta:
            comun.aviso(self, "Un producto sin receta no se puede cotizar.")
            return

        try:
            margen = comun.a_decimal(self.margen.text(), "el margen", obligatorio=False)
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        try:
            with sesion_de_trabajo() as sesion:
                if self._producto_id is None:
                    producto = maestros.crear_producto(
                        sesion,
                        self.nombre.text(),
                        descripcion=self.descripcion.text(),
                        margen_pct=margen,
                    )
                else:
                    producto = maestros.obtener_producto(sesion, self._producto_id)
                    maestros.actualizar_producto(
                        sesion,
                        producto,
                        nombre=self.nombre.text(),
                        descripcion=self.descripcion.text(),
                        margen_pct=margen,
                    )

                maestros.definir_variables(
                    sesion,
                    producto,
                    [
                        VariableNueva(
                            nombre=v["nombre"],
                            etiqueta=v["etiqueta"],
                            valor_por_defecto=v["defecto"],
                            minimo=v["minimo"],
                            maximo=v["maximo"],
                        )
                        for v in self._variables
                    ],
                )
                maestros.definir_receta(
                    sesion,
                    producto,
                    [
                        LineaNueva(
                            material_id=linea["material_id"],
                            formula=linea["formula"],
                            nota=linea["nota"],
                        )
                        for linea in self._receta
                    ],
                )
                self._producto_id = producto.id
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        self.recargar()
        comun.informar(self, "Producto guardado. Ahora puedes probar la receta abajo.")

    def _probar(self) -> None:
        if self._producto_id is None:
            comun.aviso(self, "Primero guarda el producto.")
            return

        try:
            ancho = comun.a_medida(self.prueba_ancho.text(), "el ancho")
            alto = comun.a_medida(self.prueba_alto.text(), "el alto")
            unidades = comun.a_medida(self.prueba_cantidad.text(), "la cantidad")
            variables = {
                nombre: comun.a_medida(campo.text(), nombre)
                for nombre, campo in self._campos_prueba.items()
            }
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        try:
            with sesion_de_trabajo() as sesion:
                calculo = cotizaciones.simular(
                    sesion,
                    Renglon(
                        producto_id=self._producto_id,
                        ancho=ancho,
                        alto=alto,
                        cantidad=unidades,
                        variables=variables,
                    ),
                )
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, error)
            return

        resultado = calculo.resultado
        comun.llenar(
            self.tabla_prueba,
            [
                [
                    consumo.material,
                    comun.celda(cantidad(consumo.cantidad_total), derecha=True),
                    consumo.unidad,
                    comun.celda(pesos(consumo.precio_unitario), derecha=True),
                    comun.celda(pesos(consumo.costo), derecha=True),
                ]
                for consumo in resultado.consumos
            ],
        )
        self.resultado.setText(
            f"Materiales {pesos(resultado.costo_materiales)}  ·  "
            f"Utilidad {pesos(resultado.utilidad)}  ·  "
            f"Sin IVA {pesos(resultado.precio_sin_iva)}  ·  "
            f"IVA {pesos(resultado.iva)}  ·  "
            f"<b>Total {pesos(resultado.total)}</b>"
        )
