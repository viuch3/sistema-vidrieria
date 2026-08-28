"""Estados de un trabajo y los pasos permitidos entre ellos.

El tablero del taller es esto: una cotización que avanza. No hay una tabla "obra"
aparte porque en un taller pequeño el trabajo *es* la cotización aprobada; separarlas
obligaría a mantener dos registros sincronizados para la misma realidad.

Las transiciones viven aquí, en funciones puras, y no repartidas por la interfaz: así
la regla "de ENTREGADA no se vuelve" se prueba sin abrir una ventana.
"""

from __future__ import annotations

import enum


class Estado(enum.StrEnum):
    """Por dónde va un trabajo."""

    BORRADOR = "BORRADOR"
    ENVIADA = "ENVIADA"
    APROBADA = "APROBADA"
    EN_PRODUCCION = "EN_PRODUCCION"
    EN_INSTALACION = "EN_INSTALACION"
    ENTREGADA = "ENTREGADA"
    ANULADA = "ANULADA"


#: Cómo se muestra cada estado en pantalla.
ETIQUETAS: dict[Estado, str] = {
    Estado.BORRADOR: "Borrador",
    Estado.ENVIADA: "Enviada al cliente",
    Estado.APROBADA: "Aprobada",
    Estado.EN_PRODUCCION: "En producción",
    Estado.EN_INSTALACION: "En instalación",
    Estado.ENTREGADA: "Entregada",
    Estado.ANULADA: "Anulada",
}

#: A dónde puede pasar cada estado.
TRANSICIONES: dict[Estado, frozenset[Estado]] = {
    # Se puede volver a BORRADOR mientras el cliente no haya aprobado: corregir una
    # medida antes de producir es normal, y prohibirlo empuja a crear cotizaciones
    # duplicadas.
    Estado.BORRADOR: frozenset({Estado.ENVIADA, Estado.ANULADA}),
    Estado.ENVIADA: frozenset({Estado.BORRADOR, Estado.APROBADA, Estado.ANULADA}),
    Estado.APROBADA: frozenset({Estado.EN_PRODUCCION, Estado.ANULADA}),
    # Hay trabajos que el cliente recoge en el taller y nunca pasan por instalación.
    Estado.EN_PRODUCCION: frozenset({Estado.EN_INSTALACION, Estado.ENTREGADA}),
    Estado.EN_INSTALACION: frozenset({Estado.ENTREGADA}),
    Estado.ENTREGADA: frozenset(),
    Estado.ANULADA: frozenset(),
}

#: Estados que ocupan un espacio en el tablero del taller.
EN_EL_TABLERO: tuple[Estado, ...] = (
    Estado.APROBADA,
    Estado.EN_PRODUCCION,
    Estado.EN_INSTALACION,
)

#: A partir de aquí el trabajo ya se está fabricando y las medidas no deberían cambiar.
EN_MARCHA: frozenset[Estado] = frozenset(
    {Estado.EN_PRODUCCION, Estado.EN_INSTALACION, Estado.ENTREGADA}
)


class TransicionInvalida(ValueError):
    """El paso pedido no existe. El mensaje va dirigido al usuario."""


def es_terminal(estado: Estado) -> bool:
    """Un trabajo entregado o anulado ya no se mueve."""
    return not TRANSICIONES[estado]


def siguientes(estado: Estado) -> tuple[Estado, ...]:
    """Estados a los que se puede pasar, en el orden en que se muestran."""
    permitidos = TRANSICIONES[estado]
    return tuple(candidato for candidato in Estado if candidato in permitidos)


def puede_pasar(desde: Estado, hasta: Estado) -> bool:
    return hasta in TRANSICIONES[desde]


def exigir_paso(desde: Estado, hasta: Estado) -> None:
    """Lanza `TransicionInvalida` si el paso no está permitido."""
    if desde == hasta:
        raise TransicionInvalida(f"El trabajo ya está en «{ETIQUETAS[hasta]}».")
    if not puede_pasar(desde, hasta):
        if es_terminal(desde):
            raise TransicionInvalida(
                f"Un trabajo en «{ETIQUETAS[desde]}» ya no se puede mover."
            )
        opciones = ", ".join(ETIQUETAS[e] for e in siguientes(desde))
        raise TransicionInvalida(
            f"De «{ETIQUETAS[desde]}» no se puede pasar a «{ETIQUETAS[hasta]}». "
            f"Solo a: {opciones}."
        )
