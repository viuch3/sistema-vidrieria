"""Gastos del taller: la plata que sale.

La cartera responde «¿quién me debe?». Esto responde la otra mitad: «¿en qué se me
fue?». Juntas dan la única cifra que el dueño necesita al final de la semana, que es
si entró más de lo que salió.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from vidrieria.core.tipos import CategoriaGasto, MedioPago
from vidrieria.db.modelos import Gasto

CERO = Decimal("0")


class DatosInvalidos(ValueError):
    """Falta algo o está mal escrito. El mensaje va dirigido al usuario."""


def registrar(
    sesion: Session,
    descripcion: str,
    monto: Decimal | int | str,
    *,
    categoria: CategoriaGasto | str = CategoriaGasto.MATERIALES,
    fecha: date | None = None,
    medio: MedioPago | str = MedioPago.EFECTIVO,
    proveedor: str | None = None,
    nota: str | None = None,
    material_id: int | None = None,
) -> Gasto:
    descripcion = (descripcion or "").strip()
    if not descripcion:
        raise DatosInvalidos("El gasto necesita una descripción.")

    valor = Decimal(str(monto)).quantize(Decimal("1"))
    if valor <= CERO:
        raise DatosInvalidos("El monto tiene que ser mayor que cero.")

    gasto = Gasto(
        fecha=fecha or date.today(),
        categoria=CategoriaGasto(categoria),
        descripcion=descripcion,
        proveedor=(proveedor or "").strip() or None,
        monto=valor,
        medio=MedioPago(medio),
        nota=(nota or "").strip() or None,
        material_id=material_id,
    )
    sesion.add(gasto)
    sesion.flush()
    return gasto


def eliminar(sesion: Session, gasto: Gasto) -> None:
    """Un gasto sí se borra: casi siempre es un dedazo al digitar.

    A diferencia de un abono, no hay nada colgando de él.
    """
    sesion.delete(gasto)
    sesion.flush()


def obtener(sesion: Session, gasto_id: int) -> Gasto:
    gasto = sesion.get(Gasto, gasto_id)
    if gasto is None:
        raise DatosInvalidos(f"No existe el gasto {gasto_id}.")
    return gasto


def listar(
    sesion: Session,
    desde: date,
    hasta: date,
    *,
    categoria: CategoriaGasto | str | None = None,
) -> Sequence[Gasto]:
    if desde > hasta:
        raise DatosInvalidos("La fecha inicial es posterior a la final.")

    consulta = (
        select(Gasto)
        .where(Gasto.fecha >= desde, Gasto.fecha <= hasta)
        .options(selectinload(Gasto.material))
        .order_by(Gasto.fecha.desc(), Gasto.id.desc())
    )
    if categoria is not None:
        consulta = consulta.where(Gasto.categoria == str(CategoriaGasto(categoria)))
    return list(sesion.scalars(consulta))


def total(gastos: Sequence[Gasto]) -> Decimal:
    return sum((gasto.monto for gasto in gastos), CERO)


def por_categoria(gastos: Sequence[Gasto]) -> dict[CategoriaGasto, Decimal]:
    """Cuánto se fue en cada cosa, de mayor a menor."""
    acumulado: dict[CategoriaGasto, Decimal] = {}
    for gasto in gastos:
        clave = CategoriaGasto(gasto.categoria)
        acumulado[clave] = acumulado.get(clave, CERO) + gasto.monto
    return dict(sorted(acumulado.items(), key=lambda par: par[1], reverse=True))


def por_material(gastos: Sequence[Gasto]) -> dict[str, Decimal]:
    """Cuánto se ha comprado de cada material del catálogo."""
    acumulado: dict[str, Decimal] = {}
    for gasto in gastos:
        if gasto.material is None:
            continue
        acumulado[gasto.material.nombre] = acumulado.get(gasto.material.nombre, CERO) + gasto.monto
    return dict(sorted(acumulado.items(), key=lambda par: par[1], reverse=True))
