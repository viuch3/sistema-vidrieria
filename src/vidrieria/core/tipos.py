"""Vocabulario del negocio: las clasificaciones que usa todo el sistema.

Viven en core y no junto a las tablas porque son reglas del taller, no detalles de
almacenamiento: que un material se cobre por metro lineal o por metro cuadrado
cambia el cálculo, no solo la columna donde se guarda.
"""

from __future__ import annotations

import enum


class TipoMaterial(enum.StrEnum):
    """Familias de material. Definen cómo se compra, no cómo se calcula."""

    PERFIL = "PERFIL"
    VIDRIO = "VIDRIO"
    ACCESORIO = "ACCESORIO"
    INSUMO = "INSUMO"


class UnidadMedida(enum.StrEnum):
    """Unidad en la que se cobra un material."""

    ML = "ML"  # metro lineal
    M2 = "M2"  # metro cuadrado
    UNIDAD = "UNIDAD"


class MedioPago(enum.StrEnum):
    """Cómo entró la plata."""

    EFECTIVO = "EFECTIVO"
    TRANSFERENCIA = "TRANSFERENCIA"
    TARJETA = "TARJETA"
    OTRO = "OTRO"


class CategoriaGasto(enum.StrEnum):
    """En qué se va la plata del taller.

    La lista es corta a propósito: un vidriero no lleva contabilidad por centros de
    costo, y una lista larga termina con todo en «Otro».
    """

    MATERIALES = "MATERIALES"
    HERRAMIENTA = "HERRAMIENTA"
    NOMINA = "NOMINA"
    ARRIENDO = "ARRIENDO"
    SERVICIOS = "SERVICIOS"
    TRANSPORTE = "TRANSPORTE"
    IMPUESTOS = "IMPUESTOS"
    OTRO = "OTRO"


ETIQUETA_TIPO: dict[TipoMaterial, str] = {
    TipoMaterial.PERFIL: "Perfil de aluminio",
    TipoMaterial.VIDRIO: "Vidrio",
    TipoMaterial.ACCESORIO: "Accesorio",
    TipoMaterial.INSUMO: "Insumo",
}

ETIQUETA_UNIDAD: dict[UnidadMedida, str] = {
    UnidadMedida.ML: "Metro lineal",
    UnidadMedida.M2: "Metro cuadrado",
    UnidadMedida.UNIDAD: "Unidad",
}

ETIQUETA_MEDIO: dict[MedioPago, str] = {
    MedioPago.EFECTIVO: "Efectivo",
    MedioPago.TRANSFERENCIA: "Transferencia",
    MedioPago.TARJETA: "Tarjeta",
    MedioPago.OTRO: "Otro",
}

ETIQUETA_CATEGORIA: dict[CategoriaGasto, str] = {
    CategoriaGasto.MATERIALES: "Materiales",
    CategoriaGasto.HERRAMIENTA: "Herramienta",
    CategoriaGasto.NOMINA: "Nómina y pagos a operarios",
    CategoriaGasto.ARRIENDO: "Arriendo",
    CategoriaGasto.SERVICIOS: "Servicios (luz, agua, internet)",
    CategoriaGasto.TRANSPORTE: "Transporte y acarreos",
    CategoriaGasto.IMPUESTOS: "Impuestos y trámites",
    CategoriaGasto.OTRO: "Otro",
}
