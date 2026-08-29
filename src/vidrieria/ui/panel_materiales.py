"""Pantalla de materiales: la lista de precios del taller.

Es la pantalla que el dueño va a usar más seguido, porque el aluminio sube. Subir un
precio aquí no toca ninguna cotización ya hecha.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from vidrieria.core.formato import pesos, porcentaje
from vidrieria.core.tipos import ETIQUETA_TIPO, ETIQUETA_UNIDAD, TipoMaterial, UnidadMedida
from vidrieria.db.session import sesion_de_trabajo
from vidrieria.services import maestros
from vidrieria.ui import comun


@dataclass
class FilaMaterial:
    id: int
    nombre: str
    tipo: str
    unidad: str
    precio: Decimal
    desperdicio: Decimal | None
    activo: bool
    notas: str


class PanelMateriales(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._filas: dict[int, FilaMaterial] = {}
        self._editando: int | None = None

        self.tabla = comun.tabla(
            ["Material", "Tipo", "Unidad", "Precio", "Desperdicio", "Estado"], estirar=(0, 5)
        )
        self.tabla.itemSelectionChanged.connect(self._al_seleccionar)

        self.nombre = QLineEdit()
        self.tipo = QComboBox()
        for valor, etiqueta in ETIQUETA_TIPO.items():
            self.tipo.addItem(etiqueta, str(valor))
        self.unidad = QComboBox()
        for valor, etiqueta in ETIQUETA_UNIDAD.items():
            self.unidad.addItem(etiqueta, str(valor))

        self.precio = QLineEdit()
        self.precio.setPlaceholderText("12.000")
        self.desperdicio = QLineEdit()
        self.desperdicio.setPlaceholderText("vacío = usar el general")
        self.notas = QLineEdit()
        self.activo = QCheckBox("Se puede usar en recetas y cotizaciones")
        self.activo.setChecked(True)

        formulario = QFormLayout()
        formulario.addRow("Nombre", self.nombre)
        formulario.addRow("Tipo", self.tipo)
        formulario.addRow("Se cobra por", self.unidad)
        formulario.addRow("Precio", self.precio)
        formulario.addRow("Desperdicio (0,10 = 10 %)", self.desperdicio)
        formulario.addRow("Notas", self.notas)
        formulario.addRow("", self.activo)

        self.boton_guardar = QPushButton("Guardar")
        self.boton_guardar.setObjectName("primario")
        self.boton_guardar.clicked.connect(self._guardar)
        boton_nuevo = QPushButton("Nuevo")
        boton_nuevo.clicked.connect(self.limpiar)

        botones = QHBoxLayout()
        botones.addWidget(boton_nuevo)
        botones.addStretch(1)
        botones.addWidget(self.boton_guardar)

        caja = QGroupBox("Ficha del material")
        contenido = QVBoxLayout(caja)
        contenido.addLayout(formulario)
        contenido.addLayout(botones)

        self.aviso = QLabel(
            "Cambiar un precio afecta solo a las cotizaciones nuevas: "
            "las anteriores guardan su propia copia."
        )
        self.aviso.setWordWrap(True)
        self.aviso.setObjectName("pista")

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(self.tabla, 3)
        disposicion.addWidget(caja, 2)
        disposicion.addWidget(self.aviso)

        self.recargar()

    # --- datos ---

    def recargar(self) -> None:
        with sesion_de_trabajo() as sesion:
            self._filas = {
                material.id: FilaMaterial(
                    id=material.id,
                    nombre=material.nombre,
                    tipo=str(material.tipo),
                    unidad=str(material.unidad),
                    precio=material.precio_unitario,
                    desperdicio=material.desperdicio_pct,
                    activo=material.activo,
                    notas=material.notas or "",
                )
                for material in maestros.listar_materiales(sesion, incluir_inactivos=True)
            }

        comun.llenar(
            self.tabla,
            [
                [
                    comun.celda(fila.nombre, dato=fila.id),
                    ETIQUETA_TIPO[TipoMaterial(fila.tipo)],
                    ETIQUETA_UNIDAD[UnidadMedida(fila.unidad)],
                    comun.celda(pesos(fila.precio), derecha=True),
                    comun.celda(
                        porcentaje(fila.desperdicio) if fila.desperdicio is not None else "general",
                        derecha=True,
                    ),
                    "activo" if fila.activo else "inactivo",
                ]
                for fila in self._filas.values()
            ],
        )

    # --- formulario ---

    def limpiar(self) -> None:
        self._editando = None
        self.tabla.clearSelection()
        self.nombre.clear()
        self.precio.clear()
        self.desperdicio.clear()
        self.notas.clear()
        self.activo.setChecked(True)
        self.boton_guardar.setText("Crear material")
        self.nombre.setFocus()

    def _al_seleccionar(self) -> None:
        material_id = comun.seleccionado(self.tabla)
        if material_id is None:
            return
        fila = self._filas[int(material_id)]

        self._editando = fila.id
        self.nombre.setText(fila.nombre)
        self.tipo.setCurrentIndex(self.tipo.findData(fila.tipo))
        self.unidad.setCurrentIndex(self.unidad.findData(fila.unidad))
        self.precio.setText(f"{fila.precio:.0f}")
        self.desperdicio.setText("" if fila.desperdicio is None else str(fila.desperdicio))
        self.notas.setText(fila.notas)
        self.activo.setChecked(fila.activo)
        self.boton_guardar.setText("Guardar cambios")

    def _guardar(self) -> None:
        try:
            precio = comun.a_decimal(self.precio.text(), "el precio")
            desperdicio = comun.a_decimal(
                self.desperdicio.text(), "el desperdicio", obligatorio=False
            )
        except comun.EntradaInvalida as error:
            comun.aviso(self, error)
            return

        datos = {
            "nombre": self.nombre.text(),
            "tipo": self.tipo.currentData(),
            "unidad": self.unidad.currentData(),
            "precio_unitario": precio,
            "desperdicio_pct": desperdicio,
            "notas": self.notas.text(),
            "activo": self.activo.isChecked(),
        }

        try:
            with sesion_de_trabajo() as sesion:
                if self._editando is None:
                    maestros.crear_material(
                        sesion,
                        datos["nombre"],
                        datos["tipo"],
                        datos["unidad"],
                        datos["precio_unitario"],
                        desperdicio_pct=datos["desperdicio_pct"],
                        notas=datos["notas"],
                    )
                else:
                    material = maestros.obtener_material(sesion, self._editando)
                    maestros.actualizar_material(sesion, material, **datos)
        except Exception as error:  # noqa: BLE001 - se le muestra al usuario
            comun.aviso(self, _mensaje(error, "material"))
            return

        self.recargar()
        self.limpiar()


def _mensaje(error: Exception, cosa: str) -> str:
    """Traduce los errores de la base a algo que se entienda."""
    texto = str(error)
    if "uq_" in texto or "duplicate key" in texto or "UniqueViolation" in texto:
        return f"Ya existe un {cosa} con ese nombre."
    if "ForeignKeyViolation" in texto or "violates foreign key" in texto:
        return f"No se puede: hay otros datos que dependen de este {cosa}."
    return texto
