"""Maestros del sistema: materiales, productos, sus variables y sus recetas.

La idea que gobierna este diseño: el software **no sabe** qué es una ventana
corrediza. El vidriero crea sus propios productos, declara qué medidas pide cada uno
y escribe las fórmulas que dicen cuánto material consume. Por eso no hay ninguna
tabla de "tipos de ventana" ni columnas con nombres de productos.

Variables disponibles en toda fórmula, siempre:

    ancho, alto      medidas del vano, en metros

Más las que el producto declare en `ProductoVariable` (por ejemplo `naves`).

`Estado`, `TipoMaterial`, `UnidadMedida` y `MedioPago` no se definen aquí sino en
`core`: son reglas del negocio y las reglas viven en core. Esta capa solo las
persiste, y las reexporta para que quien ya trabaja con los modelos las encuentre.
"""

from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vidrieria.core.estados import Estado
from vidrieria.core.tipos import CategoriaGasto, MedioPago, TipoMaterial, UnidadMedida
from vidrieria.db.base import Base, MarcasDeTiempo

# Dinero y cantidades: nunca Float. Ver docs/decisiones.md, punto 4.
DINERO = Numeric(14, 2)
CANTIDAD = Numeric(12, 4)
PORCENTAJE = Numeric(6, 4)  # 0.1900 = 19 %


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
    __table_args__ = (
        UniqueConstraint("producto_id", "nombre", name="variable_unica_por_producto"),
    )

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


# ---------------------------------------------------------------------------
# Comercial: clientes, cotizaciones y pagos
# ---------------------------------------------------------------------------


class Cliente(Base, MarcasDeTiempo):
    """A quién se le cotiza.

    El nombre no es único: dos personas se pueden llamar igual, y bloquearlo obliga
    a inventar nombres falsos en el mostrador.
    """

    __tablename__ = "cliente"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    documento: Mapped[str | None] = mapped_column(String(30))
    telefono: Mapped[str | None] = mapped_column(String(40))
    correo: Mapped[str | None] = mapped_column(String(120))
    direccion: Mapped[str | None] = mapped_column(String(200))
    notas: Mapped[str | None] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    cotizaciones: Mapped[list[Cotizacion]] = relationship(back_populates="cliente")

    def __repr__(self) -> str:
        return f"<Cliente {self.nombre}>"


class Cotizacion(Base, MarcasDeTiempo):
    """Una oferta al cliente, y —cuando se aprueba— el trabajo en el taller.

    Los totales se guardan calculados, no se recalculan al abrir. Ver punto 5 de
    docs/decisiones.md: el PDF que el cliente tiene en la mano no puede dejar de
    coincidir con lo que muestra el sistema porque cambió una lista de precios.
    """

    __tablename__ = "cotizacion"
    __table_args__ = (
        _check_enum("estado", Estado, "estado_cotizacion"),
        CheckConstraint("vigencia_dias > 0", name="vigencia_positiva"),
        # El consecutivo arranca de nuevo cada año, como en cualquier talonario.
        UniqueConstraint("anio", "numero", name="numero_unico_por_anio"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    anio: Mapped[int] = mapped_column(Integer, nullable=False)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("cliente.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    estado: Mapped[Estado] = mapped_column(
        _enum_texto(Estado, "estado_cotizacion"), default=Estado.BORRADOR, nullable=False
    )
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    vigencia_dias: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    direccion_obra: Mapped[str | None] = mapped_column(String(200))
    notas: Mapped[str | None] = mapped_column(Text)

    # Congelados al momento de cotizar.
    iva_pct: Mapped[Decimal] = mapped_column(PORCENTAJE, nullable=False)
    anticipo_pct: Mapped[Decimal] = mapped_column(PORCENTAJE, nullable=False)
    total_costo: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    total_utilidad: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    total_sin_iva: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    total_iva: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    total: Mapped[Decimal] = mapped_column(DINERO, nullable=False)

    cliente: Mapped[Cliente] = relationship(back_populates="cotizaciones")
    items: Mapped[list[CotizacionItem]] = relationship(
        back_populates="cotizacion",
        cascade="all, delete-orphan",
        order_by="CotizacionItem.orden",
    )
    pagos: Mapped[list[Pago]] = relationship(
        back_populates="cotizacion", order_by="Pago.fecha"
    )

    @property
    def referencia(self) -> str:
        """Cómo se nombra la cotización en papel: COT-2026-0007."""
        return f"COT-{self.anio}-{self.numero:04d}"

    def __repr__(self) -> str:
        return f"<Cotizacion {self.referencia} {self.estado}>"


class CotizacionItem(Base, MarcasDeTiempo):
    """Un renglón: un producto con sus medidas y su precio ya calculado."""

    __tablename__ = "cotizacion_item"
    __table_args__ = (
        CheckConstraint("ancho > 0 AND alto > 0", name="medidas_positivas"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cotizacion_id: Mapped[int] = mapped_column(
        ForeignKey("cotizacion.id", ondelete="CASCADE"), nullable=False, index=True
    )
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("producto.id", ondelete="RESTRICT"), nullable=False
    )

    #: Nombre del producto al momento de cotizar. Si mañana lo renombran, este
    #: renglón sigue diciendo lo que se ofreció.
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    ancho: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)
    alto: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)

    #: Las variables propias del producto, tal como se usaron: {"naves": "2"}.
    variables: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    costo_materiales: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    margen_pct: Mapped[Decimal] = mapped_column(PORCENTAJE, nullable=False)
    utilidad: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    precio_sin_iva: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    iva_pct: Mapped[Decimal] = mapped_column(PORCENTAJE, nullable=False)
    iva: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    total: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    orden: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    cotizacion: Mapped[Cotizacion] = relationship(back_populates="items")
    materiales: Mapped[list[ItemMaterial]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="ItemMaterial.orden"
    )

    def __repr__(self) -> str:
        return f"<CotizacionItem {self.descripcion} {self.ancho}x{self.alto}>"


class ItemMaterial(Base, MarcasDeTiempo):
    """El desglose congelado de un renglón: qué material, cuánto y a qué precio.

    De aquí sale la orden de taller (filtrando el dinero) y la auditoría de por qué
    un trabajo costó lo que costó, aunque después cambien recetas y precios.
    """

    __tablename__ = "item_material"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("cotizacion_item.id", ondelete="CASCADE"), nullable=False, index=True
    )
    material_id: Mapped[int] = mapped_column(
        ForeignKey("material.id", ondelete="RESTRICT"), nullable=False
    )

    material_nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    unidad: Mapped[str] = mapped_column(String(20), nullable=False)
    cantidad_neta: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)
    desperdicio_pct: Mapped[Decimal] = mapped_column(PORCENTAJE, nullable=False)
    cantidad_total: Mapped[Decimal] = mapped_column(CANTIDAD, nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    costo: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    nota: Mapped[str | None] = mapped_column(String(200))
    orden: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    item: Mapped[CotizacionItem] = relationship(back_populates="materiales")

    def __repr__(self) -> str:
        return f"<ItemMaterial {self.material_nombre} {self.cantidad_total}>"


class Pago(Base, MarcasDeTiempo):
    """Un abono recibido. Nunca se borra en cascada con la cotización.

    Por eso la clave es RESTRICT: si alguien intenta borrar un trabajo que ya tiene
    plata registrada, la base lo impide en vez de hacer desaparecer el ingreso.
    """

    __tablename__ = "pago"
    __table_args__ = (
        _check_enum("medio", MedioPago, "medio_pago"),
        CheckConstraint("monto > 0", name="monto_positivo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cotizacion_id: Mapped[int] = mapped_column(
        ForeignKey("cotizacion.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    monto: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    medio: Mapped[MedioPago] = mapped_column(
        _enum_texto(MedioPago, "medio_pago"), default=MedioPago.EFECTIVO, nullable=False
    )
    es_anticipo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    nota: Mapped[str | None] = mapped_column(String(200))

    cotizacion: Mapped[Cotizacion] = relationship(back_populates="pagos")

    def __repr__(self) -> str:
        return f"<Pago {self.monto} {self.medio}>"


# ---------------------------------------------------------------------------
# Gastos: la plata que sale
# ---------------------------------------------------------------------------


class Gasto(Base, MarcasDeTiempo):
    """Una salida de plata del taller.

    Sirve para responder «¿cuánto llevo gastado en material este mes?», que es la
    otra mitad de la pregunta que ya responde la cartera. No pretende ser
    contabilidad: no hay asientos, ni cuentas, ni cierre.

    `material_id` es opcional y solo se llena cuando la compra corresponde a un
    material del catálogo. Sirve para comparar lo que se paga con el precio que está
    cargado en la lista.
    """

    __tablename__ = "gasto"
    __table_args__ = (
        _check_enum("categoria", CategoriaGasto, "categoria_gasto"),
        _check_enum("medio", MedioPago, "medio_pago"),
        CheckConstraint("monto > 0", name="monto_positivo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    categoria: Mapped[CategoriaGasto] = mapped_column(
        _enum_texto(CategoriaGasto, "categoria_gasto"), nullable=False
    )
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    proveedor: Mapped[str | None] = mapped_column(String(120))
    monto: Mapped[Decimal] = mapped_column(DINERO, nullable=False)
    medio: Mapped[MedioPago] = mapped_column(
        _enum_texto(MedioPago, "medio_pago"), default=MedioPago.EFECTIVO, nullable=False
    )
    nota: Mapped[str | None] = mapped_column(String(200))

    # RESTRICT: si un gasto quedó asociado a un material, ese material no se borra.
    material_id: Mapped[int | None] = mapped_column(
        ForeignKey("material.id", ondelete="RESTRICT"), index=True
    )
    material: Mapped[Material | None] = relationship()

    def __repr__(self) -> str:
        return f"<Gasto {self.fecha} {self.categoria} {self.monto}>"
