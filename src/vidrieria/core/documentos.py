"""Qué información lleva cada documento.

La orden de taller no *oculta* los precios: la estructura que se le pasa al PDF
sencillamente no los contiene. Es la diferencia entre una plantilla que se puede
editar mal y una regla que se puede probar.

Estas funciones no dependen de SQLAlchemy: reciben cualquier objeto con los
atributos esperados, así que se prueban con datos de mentira.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


class MaterialDeItem(Protocol):
    material_nombre: str
    unidad: str
    cantidad_total: Decimal
    nota: str | None


class ItemDeCotizacion(Protocol):
    descripcion: str
    ancho: Decimal
    alto: Decimal
    cantidad: Decimal
    variables: dict
    materiales: list


@dataclass(frozen=True)
class MaterialTaller:
    """Un material del despiece: qué, cuánto y en qué unidad. Sin plata."""

    material: str
    unidad: str
    cantidad: Decimal
    nota: str | None = None


@dataclass(frozen=True)
class PiezaTaller:
    """Lo que el operario necesita saber para fabricar un renglón."""

    descripcion: str
    ancho: Decimal
    alto: Decimal
    cantidad: Decimal
    variables: dict[str, str]
    materiales: tuple[MaterialTaller, ...]

    @property
    def medidas(self) -> str:
        return f"{self.ancho} × {self.alto} m"


def pieza_de_taller(item: ItemDeCotizacion) -> PiezaTaller:
    """Extrae de un renglón de cotización solo lo que va al taller."""
    return PiezaTaller(
        descripcion=item.descripcion,
        ancho=item.ancho,
        alto=item.alto,
        cantidad=item.cantidad,
        variables={str(k): str(v) for k, v in dict(item.variables or {}).items()},
        materiales=tuple(
            MaterialTaller(
                material=material.material_nombre,
                unidad=material.unidad,
                cantidad=material.cantidad_total,
                nota=material.nota,
            )
            for material in item.materiales
        ),
    )


def orden_de_taller(items: list) -> tuple[PiezaTaller, ...]:
    """Todas las piezas de un trabajo."""
    return tuple(pieza_de_taller(item) for item in items)


def resumen_de_materiales(piezas: tuple[PiezaTaller, ...]) -> tuple[MaterialTaller, ...]:
    """Suma el mismo material entre piezas: la lista de compras del trabajo."""
    acumulado: dict[tuple[str, str], Decimal] = {}
    for pieza in piezas:
        for material in pieza.materiales:
            clave = (material.material, material.unidad)
            acumulado[clave] = acumulado.get(clave, Decimal("0")) + material.cantidad
    return tuple(
        MaterialTaller(material=nombre, unidad=unidad, cantidad=cantidad)
        for (nombre, unidad), cantidad in sorted(acumulado.items())
    )
