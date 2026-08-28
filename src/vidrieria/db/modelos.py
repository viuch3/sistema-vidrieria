"""Maestros del sistema: materiales, productos, sus variables y sus recetas.

La idea que gobierna este diseño: el software **no sabe** qué es una ventana
corrediza. El vidriero crea sus propios productos, declara qué medidas pide cada uno
y escribe las fórmulas que dicen cuánto material consume. Por eso no hay ninguna
tabla de "tipos de ventana" ni columnas con nombres de productos.

Variables disponibles en toda fórmula, siempre:

    ancho, alto      medidas del vano, en metros
    cantidad         cuántas unidades iguales se cotizan

Más las que el producto declare en `ProductoVariable` (por ejemplo `naves`).
"""

from __future__ import annotations

import enum
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vidrieria.db.base import Base, MarcasDeTiempo

# Dinero y cantidades: nunca Float. Ver docs/decisiones.md, punto 4.
DINERO = Numeric(14, 2)
CANTIDAD = Numeric(12, 4)
PORCENTAJE = Numeric(6, 4)  # 0.1900 = 19 %


class TipoMaterial(enum.StrEnum):
    """Familias de material. Definen cómo se compra, no cómo se calcula."""

    PERFIL = "PERFIL"
    VIDRIO = "VIDRIO"
    ACCESORIO = "ACCESORIO"
    INSUMO = "INSUMO"


class UnidadMedida(enum.StrEnum):
    """Unidad en la que se cotiza el material."""

    ML = "ML"  # metro lineal
    M2 = "M2"  # metro cuadrado
    UNIDAD = "UNIDAD"


def _enum_texto(clase: type[enum.Enum], nombre: str) -> Enum:
    """Guarda el enum como VARCHAR, no como tipo nativo de PostgreSQL.

    Agregar un valor nuevo a un tipo ENUM de PostgreSQL obliga a un ALTER TYPE; con
    un CHECK basta con recrear la restricción, que es mucho más fácil de migrar.

    Ojo: desde SQLAlchemy 1.4 este tipo **no** crea el CHECK por su cuenta. Hay que
    declararlo aparte con `_check_enum`, o la base terminará con una restricción que
    el modelo no conoce y `alembic check` la reportará como sobrante.
    """
    return Enum(clase, native_enum=False, length=20, validate_strings=True, name=nombre)


def _check_enum(columna: str, clase: type[enum.Enum], nombre: str) -> CheckConstraint:
    """CHECK que limita una columna de texto a los valores del enum."""
    valores = ", ".join(f"'{miembro.value}'" for miembro in clase)
    return CheckConstraint(f"{columna} IN ({valores})", name=nombre)


class Parametro(Base, MarcasDeTiempo):
    """Configuración editable del negocio: IVA, margen, desperdicio, anticipo…

    Se guarda como texto y lo interpreta quien lo lee, para no tener una columna
    distinta por cada tipo de valor.
    """

    __tablename__ = "parametro"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clave: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    valor: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(250))

    def __repr__(self) -> str:
        return f"<Parametro {self.clave}={self.valor!r}>"


class Material(Base, MarcasDeTiempo):
    """Algo que se compra y se consume: un perfil, un vidrio, un accesorio."""

    __tablename__ = "material"
    __table_args__ = (
        _check_enum("tipo", TipoMaterial, "tipo_material"),
        _check_enum("unidad", UnidadMedida, "unidad_medida"),
        CheckConstraint("precio_unitario >= 0", name="precio_no_negativo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    tipo: Mapped[TipoMaterial] = mapped_column(_enum_texto(TipoMaterial, "tipo_material"))
    unidad: Mapped[UnidadMedida] = mapped_column(_enum_texto(UnidadMedida, "unidad_medida"))
    precio_unitario: Mapped[Decimal] = mapped_column(DINERO, nullable=False)

    # Si queda en None se usa el desperdicio general de Parametro.
    desperdicio_pct: Mapped[Decimal | None] = mapped_column(PORCENTAJE)

    # Los materiales no se borran: se desactivan. Borrarlos rompería el histórico
    # de cotizaciones. Ver docs/decisiones.md, punto 5.
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notas: Mapped[str | None] = mapped_column(Text)

    lineas_receta: Mapped[list[RecetaLinea]] = relationship(back_populates="material")

    def __repr__(self) -> str:
        return f"<Material {self.nombre} ({self.unidad})>"


class Producto(Base, MarcasDeTiempo):
    """Algo que se cotiza. Lo crea el vidriero, no viene de fábrica."""

    __tablename__ = "producto"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)

    # Si queda en None se usa el margen general de Parametro.
    margen_pct: Mapped[Decimal | None] = mapped_column(PORCENTAJE)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    variables: Mapped[list[ProductoVariable]] = relationship(
        back_populates="producto",
        cascade="all, delete-orphan",
        order_by="ProductoVariable.orden",
    )
    receta: Mapped[list[RecetaLinea]] = relationship(
        back_populates="producto",
        cascade="all, delete-orphan",
        order_by="RecetaLinea.orden",
    )

    def __repr__(self) -> str:
        return f"<Producto {self.nombre}>"


class ProductoVariable(Base, MarcasDeTiempo):
    """Un dato extra que pide un producto, más allá de ancho, alto y cantidad.

    Ejemplo: una corrediza declara `naves`, y sus fórmulas pueden usarla.
    """

    __tablename__ = "producto_variable"
    __table_args__ = (UniqueConstraint("producto_id", "nombre", name="variable_unica_por_producto"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("producto.id", ondelete="CASCADE"), nullable=False
    )

    # Debe ser un identificador válido de Python: así se puede usar en las fórmulas.
    nombre: Mapped[str] = mapped_column(String(30), nullable=False)
    etiqueta: Mapped[str] = mapped_column(String(80), nullable=False)
    valor_por_defecto: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)
    minimo: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    maximo: Mapped[Decimal | None] = mapped_column(CANTIDAD)
    orden: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    producto: Mapped[Producto] = relationship(back_populates="variables")

    def __repr__(self) -> str:
        return f"<ProductoVariable {self.nombre}>"


class RecetaLinea(Base, MarcasDeTiempo):
    """Cuánto consume un producto de un material, escrito como fórmula.

    Ejemplos de `formula`:

        2 * (ancho + alto)      metros lineales de perfil de marco
        2 * alto * naves        metros lineales de felpa
        2 * naves               unidades de rodamiento
        ancho * alto            metros cuadrados de vidrio

    El texto se evalúa con un intérprete restringido, no con eval().
    Ver docs/decisiones.md, punto 6.
    """

    __tablename__ = "receta_linea"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("producto.id", ondelete="CASCADE"), nullable=False
    )
    # RESTRICT a propósito: un material usado en una receta no se puede borrar.
    material_id: Mapped[int] = mapped_column(
        ForeignKey("material.id", ondelete="RESTRICT"), nullable=False
    )
    formula: Mapped[str] = mapped_column(String(200), nullable=False)
    nota: Mapped[str | None] = mapped_column(String(200))
    orden: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    producto: Mapped[Producto] = relationship(back_populates="receta")
    material: Mapped[Material] = relationship(back_populates="lineas_receta")

    def __repr__(self) -> str:
        return f"<RecetaLinea producto={self.producto_id} formula={self.formula!r}>"
