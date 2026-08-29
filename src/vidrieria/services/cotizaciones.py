"""Cotizar, mover el trabajo por el tablero y registrar la plata.

Este módulo orquesta: lee de la base, le pasa números limpios al motor de `core` y
guarda el resultado **congelado**. No calcula nada por su cuenta.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from vidrieria.core import cartera
from vidrieria.core.estados import EN_EL_TABLERO, EN_MARCHA, Estado, exigir_paso
from vidrieria.core.formato import pesos, porcentaje
from vidrieria.core.precios import (
    LineaReceta,
    MaterialCalculo,
    Parametros,
    ResultadoItem,
    calcular_item,
)
from vidrieria.core.tipos import MedioPago
from vidrieria.db.modelos import (
    Cotizacion,
    CotizacionItem,
    ItemMaterial,
    Pago,
    Producto,
)
from vidrieria.services import clientes, parametros

CERO = Decimal("0")


class DatosInvalidos(ValueError):
    """Falta algo o está mal escrito. El mensaje va dirigido al usuario."""


class AnticipoInsuficiente(ValueError):
    """No se puede producir sin el anticipo. Lleva cuánto falta."""


class TrabajoEnMarcha(ValueError):
    """Ya se está fabricando: cambiar las medidas ahora sería fabricar otra cosa."""


@dataclass(frozen=True)
class Renglon:
    """Lo que el vendedor escribe en una línea del cotizador."""

    producto_id: int
    ancho: Decimal | int | str
    alto: Decimal | int | str
    cantidad: Decimal | int | str = 1
    variables: Mapping[str, Decimal | int | str] = field(default_factory=dict)


def _positivo(valor: Decimal | int | str, campo: str) -> Decimal:
    numero = Decimal(str(valor))
    if numero <= CERO:
        raise DatosInvalidos(f"{campo} tiene que ser mayor que cero.")
    return numero


def _medidas_del_renglon(producto: Producto, renglon: Renglon) -> dict[str, Decimal]:
    """Combina ancho y alto con las variables del producto, ya validadas."""
    medidas: dict[str, Decimal] = {
        "ancho": _positivo(renglon.ancho, "El ancho"),
        "alto": _positivo(renglon.alto, "El alto"),
    }

    declaradas = {variable.nombre: variable for variable in producto.variables}
    sobrantes = set(renglon.variables) - set(declaradas)
    if sobrantes:
        raise DatosInvalidos(
            f"«{sorted(sobrantes)[0]}» no es un dato de «{producto.nombre}»."
        )

    for nombre, variable in declaradas.items():
        crudo = renglon.variables.get(nombre, variable.valor_por_defecto)
        try:
            valor = Decimal(str(crudo))
        except Exception as error:
            raise DatosInvalidos(f"«{variable.etiqueta}» tiene que ser un número.") from error

        if variable.minimo is not None and valor < variable.minimo:
            raise DatosInvalidos(f"«{variable.etiqueta}» no puede ser menor que {variable.minimo}.")
        if variable.maximo is not None and valor > variable.maximo:
            raise DatosInvalidos(f"«{variable.etiqueta}» no puede ser mayor que {variable.maximo}.")
        medidas[nombre] = valor

    return medidas


def _receta_para_calculo(producto: Producto) -> list[LineaReceta]:
    if not producto.receta:
        raise DatosInvalidos(f"«{producto.nombre}» no tiene receta: no se puede cotizar.")

    lineas: list[LineaReceta] = []
    for linea in producto.receta:
        material = linea.material
        if not material.activo:
            raise DatosInvalidos(
                f"El material «{material.nombre}» está inactivo y «{producto.nombre}» lo usa."
            )
        lineas.append(
            LineaReceta(
                material=MaterialCalculo(
                    nombre=material.nombre,
                    unidad=str(material.unidad),
                    precio_unitario=material.precio_unitario,
                    desperdicio_pct=material.desperdicio_pct,
                ),
                formula=linea.formula,
                nota=linea.nota,
            )
        )
    return lineas


@dataclass(frozen=True)
class Calculo:
    """Un renglón ya calculado, todavía sin guardar."""

    producto: Producto
    medidas: dict[str, Decimal]
    cantidad: Decimal
    resultado: ResultadoItem


def _calcular(sesion: Session, renglon: Renglon, opciones: Parametros) -> Calculo:
    producto = sesion.get(Producto, renglon.producto_id)
    if producto is None:
        raise DatosInvalidos(f"No existe el producto {renglon.producto_id}.")
    if not producto.activo:
        raise DatosInvalidos(f"«{producto.nombre}» está inactivo.")

    medidas = _medidas_del_renglon(producto, renglon)
    cantidad = _positivo(renglon.cantidad, "La cantidad")
    receta = _receta_para_calculo(producto)

    resultado = calcular_item(
        receta, medidas, opciones, cantidad=cantidad, margen_pct=producto.margen_pct
    )
    return Calculo(producto=producto, medidas=medidas, cantidad=cantidad, resultado=resultado)


def simular(sesion: Session, renglon: Renglon) -> Calculo:
    """Calcula un renglón sin guardar nada.

    Es lo que usa el cotizador para mostrar el precio mientras se escriben las
    medidas, y la pantalla de recetas para probar una fórmula recién escrita.
    """
    return _calcular(sesion, renglon, parametros.parametros_de_calculo(sesion))


def _armar_item(
    sesion: Session, renglon: Renglon, opciones: Parametros, orden: int
) -> CotizacionItem:
    calculo = _calcular(sesion, renglon, opciones)
    resultado = calculo.resultado

    item = CotizacionItem(
        producto_id=calculo.producto.id,
        descripcion=calculo.producto.nombre,
        ancho=calculo.medidas["ancho"],
        alto=calculo.medidas["alto"],
        cantidad=calculo.cantidad,
        variables={
            nombre: str(valor)
            for nombre, valor in calculo.medidas.items()
            if nombre not in ("ancho", "alto")
        },
        costo_materiales=resultado.costo_materiales,
        margen_pct=resultado.margen_pct,
        utilidad=resultado.utilidad,
        precio_sin_iva=resultado.precio_sin_iva,
        iva_pct=resultado.iva_pct,
        iva=resultado.iva,
        total=resultado.total,
        orden=orden,
    )

    # El desglose se guarda tal como quedó. Ver punto 5 de docs/decisiones.md.
    item.materiales = [
        ItemMaterial(
            material_id=linea_receta.material_id,
            material_nombre=consumo.material,
            unidad=consumo.unidad,
            cantidad_neta=consumo.cantidad_neta,
            desperdicio_pct=consumo.desperdicio_pct,
            cantidad_total=consumo.cantidad_total,
            precio_unitario=consumo.precio_unitario,
            costo=consumo.costo,
            nota=consumo.nota,
            orden=posicion,
        )
        for posicion, (linea_receta, consumo) in enumerate(
            zip(calculo.producto.receta, resultado.consumos, strict=True)
        )
    ]
    return item


def _recalcular_totales(cotizacion: Cotizacion) -> None:
    cotizacion.total_costo = sum((i.costo_materiales for i in cotizacion.items), CERO)
    cotizacion.total_utilidad = sum((i.utilidad for i in cotizacion.items), CERO)
    cotizacion.total_sin_iva = sum((i.precio_sin_iva for i in cotizacion.items), CERO)
    cotizacion.total_iva = sum((i.iva for i in cotizacion.items), CERO)
    cotizacion.total = sum((i.total for i in cotizacion.items), CERO)


def _siguiente_numero(sesion: Session, anio: int) -> int:
    """El consecutivo del año. Reinicia en 1 cada enero, como un talonario."""
    ultimo = sesion.scalar(select(func.max(Cotizacion.numero)).where(Cotizacion.anio == anio))
    return int(ultimo or 0) + 1


def crear(
    sesion: Session,
    cliente_id: int,
    renglones: Iterable[Renglon],
    *,
    fecha: date | None = None,
    direccion_obra: str | None = None,
    notas: str | None = None,
) -> Cotizacion:
    """Crea una cotización en borrador con sus renglones ya calculados."""
    renglones = list(renglones)
    if not renglones:
        raise DatosInvalidos("La cotización necesita al menos un renglón.")

    cliente = clientes.obtener(sesion, cliente_id)
    opciones = parametros.parametros_de_calculo(sesion)

    # Los renglones se calculan ANTES de crear la cotización. Si se crea primero,
    # asignarle el cliente enlaza la cotización a cliente.cotizaciones sin que esté
    # todavía en la sesión, y cada consulta posterior dispara un autoflush que avisa
    # "Object of type <Cotizacion> not in session".
    items = [
        _armar_item(sesion, renglon, opciones, orden) for orden, renglon in enumerate(renglones)
    ]

    dia = fecha or date.today()
    cotizacion = Cotizacion(
        anio=dia.year,
        numero=_siguiente_numero(sesion, dia.year),
        cliente=cliente,
        estado=Estado.BORRADOR,
        fecha=dia,
        vigencia_dias=parametros.leer_entero(sesion, "vigencia_dias"),
        direccion_obra=(direccion_obra or "").strip() or None,
        notas=(notas or "").strip() or None,
        iva_pct=opciones.iva_pct,
        anticipo_pct=parametros.leer_decimal(sesion, "anticipo_pct"),
        total_costo=CERO,
        total_utilidad=CERO,
        total_sin_iva=CERO,
        total_iva=CERO,
        total=CERO,
    )
    cotizacion.items = items
    _recalcular_totales(cotizacion)

    sesion.add(cotizacion)
    sesion.flush()
    return cotizacion


def obtener(sesion: Session, cotizacion_id: int) -> Cotizacion:
    """Trae la cotización con todo lo que necesitan los documentos ya cargado.

    Sin esto, generar un PDF fuera de la sesión revienta con DetachedInstanceError al
    recorrer los renglones, y dentro de la sesión hace una consulta por cada uno.
    """
    cotizacion = sesion.scalar(
        select(Cotizacion)
        .where(Cotizacion.id == cotizacion_id)
        .options(
            selectinload(Cotizacion.cliente),
            selectinload(Cotizacion.items).selectinload(CotizacionItem.materiales),
            selectinload(Cotizacion.pagos),
        )
    )
    if cotizacion is None:
        raise DatosInvalidos(f"No existe la cotización {cotizacion_id}.")
    return cotizacion


def reemplazar_renglones(
    sesion: Session, cotizacion: Cotizacion, renglones: Iterable[Renglon]
) -> Cotizacion:
    """Vuelve a calcular la cotización con otros renglones y los precios de hoy."""
    if cotizacion.estado in EN_MARCHA:
        raise TrabajoEnMarcha(
            "El trabajo ya está en fabricación: cambiar las medidas ahora sería otro trabajo."
        )

    renglones = list(renglones)
    if not renglones:
        raise DatosInvalidos("La cotización necesita al menos un renglón.")

    opciones = parametros.parametros_de_calculo(sesion)
    cotizacion.iva_pct = opciones.iva_pct
    cotizacion.items = [
        _armar_item(sesion, renglon, opciones, orden) for orden, renglon in enumerate(renglones)
    ]
    _recalcular_totales(cotizacion)
    sesion.flush()
    return cotizacion


# --- tablero ---------------------------------------------------------------


def cambiar_estado(sesion: Session, cotizacion: Cotizacion, nuevo: Estado) -> Cotizacion:
    """Mueve el trabajo, exigiendo el anticipo antes de producir."""
    nuevo = Estado(nuevo)
    exigir_paso(cotizacion.estado, nuevo)

    if nuevo == Estado.EN_PRODUCCION:
        resumen = resumen_de_cobro(cotizacion)
        if not cartera.cubre_anticipo(resumen, cotizacion.anticipo_pct):
            minimo = cartera.anticipo_minimo(cotizacion.total, cotizacion.anticipo_pct)
            raise AnticipoInsuficiente(
                f"Para producir hace falta un anticipo de {pesos(minimo)}, "
                f"que es el {porcentaje(cotizacion.anticipo_pct)} de {pesos(cotizacion.total)}.\n\n"
                f"Abonado hasta ahora: {pesos(resumen.pagado)}.\n"
                f"Falta: {pesos(minimo - resumen.pagado)}."
            )

    cotizacion.estado = nuevo
    sesion.flush()
    return cotizacion


def todas(sesion: Session) -> Sequence[Cotizacion]:
    """Todas las cotizaciones vivas, con cliente y pagos ya cargados.

    Excluye las anuladas: ocupan espacio en el tablero y no hay nada que hacer con
    ellas.
    """
    return list(
        sesion.scalars(
            select(Cotizacion)
            .where(Cotizacion.estado != str(Estado.ANULADA))
            .options(selectinload(Cotizacion.cliente), selectinload(Cotizacion.pagos))
            .order_by(Cotizacion.fecha.desc(), Cotizacion.numero.desc())
        )
    )


def tablero(sesion: Session) -> dict[Estado, list[Cotizacion]]:
    """Los trabajos en curso, agrupados por columna."""
    consulta = (
        select(Cotizacion)
        .where(Cotizacion.estado.in_([str(estado) for estado in EN_EL_TABLERO]))
        .options(selectinload(Cotizacion.cliente))
        .order_by(Cotizacion.fecha, Cotizacion.numero)
    )
    columnas: dict[Estado, list[Cotizacion]] = {estado: [] for estado in EN_EL_TABLERO}
    for cotizacion in sesion.scalars(consulta):
        columnas[Estado(cotizacion.estado)].append(cotizacion)
    return columnas


# --- plata -----------------------------------------------------------------


def resumen_de_cobro(cotizacion: Cotizacion) -> cartera.Resumen:
    return cartera.resumir(cotizacion.total, [pago.monto for pago in cotizacion.pagos])


def registrar_pago(
    sesion: Session,
    cotizacion: Cotizacion,
    monto: Decimal | int | str,
    *,
    medio: MedioPago | str = MedioPago.EFECTIVO,
    fecha: date | None = None,
    nota: str | None = None,
    permitir_exceso: bool = False,
) -> Pago:
    """Registra un abono, sin dejar cobrar de más por accidente."""
    if cotizacion.estado == Estado.ANULADA:
        raise DatosInvalidos("No se registran abonos sobre un trabajo anulado.")

    resumen = resumen_de_cobro(cotizacion)
    validado = cartera.validar_abono(Decimal(str(monto)), resumen, permitir_exceso=permitir_exceso)

    pago = Pago(
        cotizacion=cotizacion,
        fecha=fecha or date.today(),
        monto=validado,
        medio=MedioPago(medio),
        # El primer abono de un trabajo es el anticipo.
        es_anticipo=not cotizacion.pagos,
        nota=(nota or "").strip() or None,
    )
    sesion.add(pago)
    sesion.flush()
    return pago


def pendientes_de_cobro(sesion: Session) -> list[tuple[Cotizacion, cartera.Resumen]]:
    """Trabajos aprobados con saldo. Es la pregunta «¿quién me debe?»."""
    consulta = (
        select(Cotizacion)
        .where(~Cotizacion.estado.in_([str(Estado.BORRADOR), str(Estado.ANULADA)]))
        .options(selectinload(Cotizacion.cliente), selectinload(Cotizacion.pagos))
        .order_by(Cotizacion.fecha)
    )
    resultado = []
    for cotizacion in sesion.scalars(consulta):
        resumen = resumen_de_cobro(cotizacion)
        if not resumen.esta_pagado:
            resultado.append((cotizacion, resumen))
    return resultado


def ingresos(sesion: Session, desde: date, hasta: date) -> tuple[Sequence[Pago], Decimal]:
    """Abonos recibidos en un rango de fechas, y su suma."""
    if desde > hasta:
        raise DatosInvalidos("La fecha inicial es posterior a la final.")

    pagos = list(
        sesion.scalars(
            select(Pago)
            .where(Pago.fecha >= desde, Pago.fecha <= hasta)
            .options(selectinload(Pago.cotizacion).selectinload(Cotizacion.cliente))
            .order_by(Pago.fecha, Pago.id)
        )
    )
    return pagos, sum((pago.monto for pago in pagos), CERO)
