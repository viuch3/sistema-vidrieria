"""Materiales, productos y recetas: lo que el vidriero configura una vez.

Toda fórmula pasa por `formulas.validar` antes de guardarse. Una receta rota tiene
que fallar aquí, en la pantalla de configuración con tiempo para pensar, y no en el
mostrador con el cliente enfrente.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from vidrieria.core.formulas import validar, validar_nombre_variable
from vidrieria.core.tipos import TipoMaterial, UnidadMedida
from vidrieria.db.modelos import Material, Producto, ProductoVariable, RecetaLinea


class DatosInvalidos(ValueError):
    """Falta algo o está mal escrito. El mensaje va dirigido al usuario."""


@dataclass(frozen=True)
class VariableNueva:
    """Un dato extra que pide un producto, tal como se escribe en la pantalla."""

    nombre: str
    etiqueta: str
    valor_por_defecto: Decimal | int | str
    minimo: Decimal | int | str | None = None
    maximo: Decimal | int | str | None = None


@dataclass(frozen=True)
class LineaNueva:
    """Una línea de receta: qué material y con qué fórmula."""

    material_id: int
    formula: str
    nota: str | None = None


# --- materiales ------------------------------------------------------------


def crear_material(
    sesion: Session,
    nombre: str,
    tipo: TipoMaterial | str,
    unidad: UnidadMedida | str,
    precio_unitario: Decimal | int | str,
    *,
    desperdicio_pct: Decimal | int | str | None = None,
    notas: str | None = None,
) -> Material:
    nombre = (nombre or "").strip()
    if not nombre:
        raise DatosInvalidos("El material necesita un nombre.")

    precio = Decimal(str(precio_unitario))
    if precio < 0:
        raise DatosInvalidos("El precio no puede ser negativo.")

    material = Material(
        nombre=nombre,
        tipo=TipoMaterial(tipo),
        unidad=UnidadMedida(unidad),
        precio_unitario=precio,
        desperdicio_pct=None if desperdicio_pct is None else Decimal(str(desperdicio_pct)),
        notas=(notas or "").strip() or None,
    )
    sesion.add(material)
    sesion.flush()
    return material


def actualizar_precio(sesion: Session, material: Material, precio: Decimal | int | str) -> Material:
    """Sube o baja un precio.

    Solo afecta a las cotizaciones nuevas: las anteriores guardan su propia copia.
    """
    nuevo = Decimal(str(precio))
    if nuevo < 0:
        raise DatosInvalidos("El precio no puede ser negativo.")
    material.precio_unitario = nuevo
    sesion.flush()
    return material


def actualizar_material(sesion: Session, material: Material, **campos) -> Material:
    """Cambia los datos de un material ya existente.

    Cambiar el precio solo afecta a las cotizaciones nuevas: las anteriores guardan
    su propia copia.
    """
    if "nombre" in campos:
        nombre = (campos.pop("nombre") or "").strip()
        if not nombre:
            raise DatosInvalidos("El material necesita un nombre.")
        material.nombre = nombre
    if "tipo" in campos:
        material.tipo = TipoMaterial(campos.pop("tipo"))
    if "unidad" in campos:
        material.unidad = UnidadMedida(campos.pop("unidad"))
    if "precio_unitario" in campos:
        actualizar_precio(sesion, material, campos.pop("precio_unitario"))
    if "desperdicio_pct" in campos:
        valor = campos.pop("desperdicio_pct")
        material.desperdicio_pct = None if valor is None else Decimal(str(valor))
    if "notas" in campos:
        material.notas = (campos.pop("notas") or "").strip() or None
    if "activo" in campos:
        material.activo = bool(campos.pop("activo"))

    if campos:
        raise DatosInvalidos(f"«{sorted(campos)[0]}» no es un dato del material.")

    sesion.flush()
    return material


def desactivar_material(sesion: Session, material: Material) -> None:
    """No se borra: hay recetas y cotizaciones que lo nombran."""
    material.activo = False
    sesion.flush()


def listar_materiales(
    sesion: Session, *, incluir_inactivos: bool = False, tipo: TipoMaterial | None = None
) -> Sequence[Material]:
    consulta = select(Material).order_by(Material.nombre)
    if not incluir_inactivos:
        consulta = consulta.where(Material.activo.is_(True))
    if tipo is not None:
        consulta = consulta.where(Material.tipo == TipoMaterial(tipo))
    return list(sesion.scalars(consulta))


def obtener_material(sesion: Session, material_id: int) -> Material:
    material = sesion.get(Material, material_id)
    if material is None:
        raise DatosInvalidos(f"No existe el material {material_id}.")
    return material


# --- productos y recetas ---------------------------------------------------


def crear_producto(
    sesion: Session,
    nombre: str,
    *,
    descripcion: str | None = None,
    margen_pct: Decimal | int | str | None = None,
) -> Producto:
    nombre = (nombre or "").strip()
    if not nombre:
        raise DatosInvalidos("El producto necesita un nombre.")

    producto = Producto(
        nombre=nombre,
        descripcion=(descripcion or "").strip() or None,
        margen_pct=None if margen_pct is None else Decimal(str(margen_pct)),
    )
    sesion.add(producto)
    sesion.flush()
    return producto


def definir_variables(
    sesion: Session, producto: Producto, variables: Iterable[VariableNueva]
) -> Producto:
    """Reemplaza las variables del producto por las que se pasen.

    Los nombres se validan contra las reglas de las fórmulas: si no se pueden
    escribir dentro de una fórmula, no sirven.
    """
    nuevas: list[ProductoVariable] = []
    vistos: set[str] = set()

    for orden, variable in enumerate(variables):
        nombre = validar_nombre_variable(variable.nombre)
        if nombre in vistos:
            raise DatosInvalidos(f"La variable «{nombre}» está repetida.")
        vistos.add(nombre)

        minimo = None if variable.minimo is None else Decimal(str(variable.minimo))
        maximo = None if variable.maximo is None else Decimal(str(variable.maximo))
        defecto = Decimal(str(variable.valor_por_defecto))

        if minimo is not None and maximo is not None and minimo > maximo:
            raise DatosInvalidos(f"En «{nombre}», el mínimo es mayor que el máximo.")
        if minimo is not None and defecto < minimo:
            raise DatosInvalidos(f"En «{nombre}», el valor por defecto es menor que el mínimo.")
        if maximo is not None and defecto > maximo:
            raise DatosInvalidos(f"En «{nombre}», el valor por defecto es mayor que el máximo.")

        nuevas.append(
            ProductoVariable(
                nombre=nombre,
                etiqueta=(variable.etiqueta or nombre).strip(),
                valor_por_defecto=defecto,
                minimo=minimo,
                maximo=maximo,
                orden=orden,
            )
        )

    producto.variables = nuevas
    sesion.flush()
    return producto


def definir_receta(sesion: Session, producto: Producto, lineas: Iterable[LineaNueva]) -> Producto:
    """Reemplaza la receta del producto. Valida cada fórmula antes de guardar."""
    disponibles = [variable.nombre for variable in producto.variables]
    nuevas: list[RecetaLinea] = []

    for orden, linea in enumerate(lineas):
        material = obtener_material(sesion, linea.material_id)
        formula = (linea.formula or "").strip()
        try:
            validar(formula, disponibles)
        except Exception as error:
            raise DatosInvalidos(f"En «{material.nombre}»: {error}") from error

        nuevas.append(
            RecetaLinea(
                material_id=material.id,
                formula=formula,
                nota=(linea.nota or "").strip() or None,
                orden=orden,
            )
        )

    if not nuevas:
        raise DatosInvalidos("Un producto sin receta no se puede cotizar.")

    producto.receta = nuevas
    sesion.flush()
    return producto


def actualizar_producto(sesion: Session, producto: Producto, **campos) -> Producto:
    if "nombre" in campos:
        nombre = (campos.pop("nombre") or "").strip()
        if not nombre:
            raise DatosInvalidos("El producto necesita un nombre.")
        producto.nombre = nombre
    if "descripcion" in campos:
        producto.descripcion = (campos.pop("descripcion") or "").strip() or None
    if "margen_pct" in campos:
        valor = campos.pop("margen_pct")
        producto.margen_pct = None if valor is None else Decimal(str(valor))
    if "activo" in campos:
        producto.activo = bool(campos.pop("activo"))

    if campos:
        raise DatosInvalidos(f"«{sorted(campos)[0]}» no es un dato del producto.")

    sesion.flush()
    return producto


def desactivar_producto(sesion: Session, producto: Producto) -> None:
    producto.activo = False
    sesion.flush()


def listar_productos(sesion: Session, *, incluir_inactivos: bool = False) -> Sequence[Producto]:
    consulta = (
        select(Producto)
        .options(selectinload(Producto.variables), selectinload(Producto.receta))
        .order_by(Producto.nombre)
    )
    if not incluir_inactivos:
        consulta = consulta.where(Producto.activo.is_(True))
    return list(sesion.scalars(consulta))


def obtener_producto(sesion: Session, producto_id: int) -> Producto:
    producto = sesion.get(Producto, producto_id)
    if producto is None:
        raise DatosInvalidos(f"No existe el producto {producto_id}.")
    return producto
