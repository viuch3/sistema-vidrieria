"""Cotizar de punta a punta: el mismo ejemplo del motor, pero pasando por la base.

Sirve de red de seguridad para lo que más duele: que el total guardado no coincida
con el calculado, que un precio nuevo cambie una cotización vieja, o que un trabajo
se mande a producción sin anticipo.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from vidrieria.core import cartera
from vidrieria.core.estados import Estado, TransicionInvalida
from vidrieria.services import clientes, cotizaciones, maestros, parametros
from vidrieria.services.cotizaciones import (
    AnticipoInsuficiente,
    DatosInvalidos,
    Renglon,
    TrabajoEnMarcha,
)
from vidrieria.services.maestros import LineaNueva, VariableNueva

TOTAL_ESPERADO = Decimal("444037")


@pytest.fixture
def taller(sesion):
    """Un taller mínimo: parámetros, tres materiales y una corrediza de 2 naves."""
    parametros.asegurar(sesion)

    perfil = maestros.crear_material(sesion, "Perfil marco", "PERFIL", "ML", "12000")
    vidrio = maestros.crear_material(
        sesion, "Vidrio 4 mm", "VIDRIO", "M2", "28000", desperdicio_pct="0.05"
    )
    rodamiento = maestros.crear_material(
        sesion, "Rodamiento", "ACCESORIO", "UNIDAD", "3500", desperdicio_pct="0"
    )

    producto = maestros.crear_producto(sesion, "Ventana corrediza 2 naves")
    maestros.definir_variables(
        sesion, producto, [VariableNueva("naves", "Número de naves", 2, minimo=1, maximo=6)]
    )
    maestros.definir_receta(
        sesion,
        producto,
        [
            LineaNueva(perfil.id, "2 * (ancho + alto)"),
            LineaNueva(vidrio.id, "ancho * alto"),
            LineaNueva(rodamiento.id, "2 * naves"),
        ],
    )

    cliente = clientes.crear(sesion, "Don Luis", telefono="3001234567")
    return {"cliente": cliente, "producto": producto, "perfil": perfil}


def cotizar(sesion, taller, **extra):
    renglon = Renglon(
        producto_id=taller["producto"].id, ancho="1.20", alto="1.50", cantidad=2, **extra
    )
    return cotizaciones.crear(sesion, taller["cliente"].id, [renglon])


# --- cálculo ---------------------------------------------------------------


def test_el_total_guardado_es_el_del_motor(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    assert cotizacion.total == TOTAL_ESPERADO
    assert cotizacion.total_costo == Decimal("276400")


def test_los_totales_son_la_suma_de_los_renglones(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    assert cotizacion.total == sum(item.total for item in cotizacion.items)


def test_se_guarda_el_desglose_de_materiales(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    desglose = {m.material_nombre: m for m in cotizacion.items[0].materiales}
    assert set(desglose) == {"Perfil marco", "Vidrio 4 mm", "Rodamiento"}
    assert desglose["Perfil marco"].cantidad_total == Decimal("11.88")
    assert sum(m.costo for m in cotizacion.items[0].materiales) == cotizacion.total_costo


def test_subir_el_precio_no_cambia_una_cotizacion_ya_hecha(sesion, taller):
    """El punto 5 de decisiones, comprobado: los precios quedan congelados."""
    cotizacion = cotizar(sesion, taller)
    antes = cotizacion.total

    maestros.actualizar_precio(sesion, taller["perfil"], "24000")
    sesion.refresh(cotizacion)

    assert cotizacion.total == antes
    assert cotizacion.items[0].materiales[0].precio_unitario == Decimal("12000")

    nueva = cotizar(sesion, taller)
    assert nueva.total > antes


def test_la_variable_del_producto_cambia_el_precio(sesion, taller):
    dos = cotizar(sesion, taller)
    cuatro = cotizar(sesion, taller, variables={"naves": 4})
    assert cuatro.total > dos.total


def test_una_variable_fuera_de_rango_se_rechaza(sesion, taller):
    with pytest.raises(DatosInvalidos) as error:
        cotizar(sesion, taller, variables={"naves": 99})
    assert "Número de naves" in str(error.value)


def test_un_dato_que_el_producto_no_pide_se_rechaza(sesion, taller):
    with pytest.raises(DatosInvalidos) as error:
        cotizar(sesion, taller, variables={"colores": 2})
    assert "colores" in str(error.value)


def test_no_se_cotiza_con_medidas_en_cero(sesion, taller):
    with pytest.raises(DatosInvalidos):
        cotizaciones.crear(
            sesion,
            taller["cliente"].id,
            [Renglon(taller["producto"].id, ancho="0", alto="1.5")],
        )


def test_no_se_cotiza_un_material_inactivo(sesion, taller):
    maestros.desactivar_material(sesion, taller["perfil"])
    with pytest.raises(DatosInvalidos) as error:
        cotizar(sesion, taller)
    assert "inactivo" in str(error.value)


def test_los_numeros_de_cotizacion_son_consecutivos(sesion, taller):
    primera = cotizar(sesion, taller)
    segunda = cotizar(sesion, taller)
    assert segunda.numero == primera.numero + 1


def test_la_referencia_se_lee_como_en_papel(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    assert cotizacion.referencia == f"COT-{date.today().year}-{cotizacion.numero:04d}"


def test_el_consecutivo_reinicia_cada_año(sesion, taller):
    """Como un talonario: en enero se vuelve a empezar en 1."""
    del_ano_pasado = cotizaciones.crear(
        sesion,
        taller["cliente"].id,
        [Renglon(taller["producto"].id, "1.20", "1.50")],
        fecha=date(date.today().year - 1, 12, 20),
    )
    de_este_ano = cotizar(sesion, taller)

    assert del_ano_pasado.numero == 1
    assert de_este_ano.numero == 1
    assert del_ano_pasado.referencia != de_este_ano.referencia


# --- tablero ---------------------------------------------------------------


def test_el_camino_normal_hasta_entregar(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.APROBADA)
    cotizaciones.registrar_pago(sesion, cotizacion, cotizacion.total / 2)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_PRODUCCION)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_INSTALACION)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENTREGADA)
    assert cotizacion.estado == Estado.ENTREGADA


def test_no_se_produce_sin_anticipo(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.APROBADA)

    with pytest.raises(AnticipoInsuficiente) as error:
        cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_PRODUCCION)
    assert "222.019" in str(error.value)


def test_abonar_exactamente_lo_que_pide_el_sistema_alcanza(sesion, taller):
    """Lo que dice el mensaje y lo que el sistema acepta tienen que ser lo mismo."""
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.APROBADA)

    minimo = cartera.anticipo_minimo(cotizacion.total, cotizacion.anticipo_pct)
    cotizaciones.registrar_pago(sesion, cotizacion, minimo)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_PRODUCCION)

    assert cotizacion.estado == Estado.EN_PRODUCCION


def test_no_se_salta_estados(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    with pytest.raises(TransicionInvalida):
        cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_PRODUCCION)


def test_no_se_cambian_las_medidas_de_algo_que_ya_se_fabrica(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.APROBADA)
    cotizaciones.registrar_pago(sesion, cotizacion, cotizacion.total)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.EN_PRODUCCION)

    with pytest.raises(TrabajoEnMarcha):
        cotizaciones.reemplazar_renglones(
            sesion, cotizacion, [Renglon(taller["producto"].id, "2.00", "2.00")]
        )


def test_el_tablero_agrupa_por_columna(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.APROBADA)

    columnas = cotizaciones.tablero(sesion)
    assert cotizacion in columnas[Estado.APROBADA]
    assert columnas[Estado.EN_INSTALACION] == []


# --- plata -----------------------------------------------------------------


def test_el_primer_abono_queda_marcado_como_anticipo(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    primero = cotizaciones.registrar_pago(sesion, cotizacion, "100000")
    segundo = cotizaciones.registrar_pago(sesion, cotizacion, "50000")
    assert primero.es_anticipo
    assert not segundo.es_anticipo


def test_no_se_cobra_mas_del_saldo(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.registrar_pago(sesion, cotizacion, cotizacion.total)
    with pytest.raises(Exception) as error:
        cotizaciones.registrar_pago(sesion, cotizacion, "1000")
    assert "saldo" in str(error.value)


def test_quien_debe_y_cuanto(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.registrar_pago(sesion, cotizacion, "200000")

    pendientes = dict(cotizaciones.pendientes_de_cobro(sesion))
    assert cotizacion in pendientes
    assert pendientes[cotizacion].saldo == TOTAL_ESPERADO - Decimal("200000")


def test_lo_pagado_completo_sale_de_la_cartera(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    cotizaciones.cambiar_estado(sesion, cotizacion, Estado.ENVIADA)
    cotizaciones.registrar_pago(sesion, cotizacion, cotizacion.total)
    assert cotizacion not in dict(cotizaciones.pendientes_de_cobro(sesion))


def test_un_borrador_no_es_cartera(sesion, taller):
    """Todavía no hay nada que cobrar: el cliente ni siquiera la ha visto."""
    cotizacion = cotizar(sesion, taller)
    assert cotizacion not in dict(cotizaciones.pendientes_de_cobro(sesion))


def test_ingresos_del_periodo(sesion, taller):
    cotizacion = cotizar(sesion, taller)
    hoy = date.today()
    cotizaciones.registrar_pago(sesion, cotizacion, "100000", fecha=hoy)
    cotizaciones.registrar_pago(sesion, cotizacion, "50000", fecha=hoy - timedelta(days=10))

    _, total = cotizaciones.ingresos(sesion, hoy, hoy)
    assert total == Decimal("100000.00")

    _, total_mes = cotizaciones.ingresos(sesion, hoy - timedelta(days=30), hoy)
    assert total_mes == Decimal("150000.00")


def test_simular_calcula_sin_guardar_nada(sesion, taller):
    """Es lo que alimenta el precio en vivo del cotizador."""
    antes = len(cotizaciones.tablero(sesion)[Estado.APROBADA])
    calculo = cotizaciones.simular(
        sesion, Renglon(taller["producto"].id, "1.20", "1.50", cantidad=2, variables={"naves": 2})
    )
    assert calculo.resultado.total == TOTAL_ESPERADO
    assert len(cotizaciones.tablero(sesion)[Estado.APROBADA]) == antes
