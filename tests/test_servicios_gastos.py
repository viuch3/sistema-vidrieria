"""Gastos y caja: la otra mitad de la plata."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from vidrieria.core.tipos import CategoriaGasto, MedioPago
from vidrieria.services import caja, clientes, cotizaciones, gastos, maestros, parametros
from vidrieria.services.cotizaciones import Renglon
from vidrieria.services.maestros import LineaNueva

HOY = date.today()
AYER = HOY - timedelta(days=1)
HACE_UN_MES = HOY - timedelta(days=30)


@pytest.fixture
def perfil(sesion):
    return maestros.crear_material(sesion, "Perfil marco", "PERFIL", "ML", "12000")


def test_registrar_un_gasto(sesion):
    gasto = gastos.registrar(sesion, "Compra de perfilería", "450000", proveedor="Aluminios SAS")
    assert gasto.monto == Decimal("450000")
    assert gasto.categoria == CategoriaGasto.MATERIALES
    assert gasto.fecha == HOY


def test_el_monto_se_guarda_en_pesos_enteros(sesion):
    gasto = gastos.registrar(sesion, "Tornillos", "12500.60")
    assert gasto.monto == Decimal("12501")


def test_un_gasto_necesita_descripcion_y_monto(sesion):
    with pytest.raises(gastos.DatosInvalidos):
        gastos.registrar(sesion, "   ", "1000")
    with pytest.raises(gastos.DatosInvalidos):
        gastos.registrar(sesion, "Algo", "0")


def test_un_gasto_se_puede_borrar(sesion):
    """A diferencia de un abono: no hay nada colgando de él y suele ser un dedazo."""
    gasto = gastos.registrar(sesion, "Duplicado por error", "50000")
    gastos.eliminar(sesion, gasto)
    assert gastos.listar(sesion, HOY, HOY) == []


def test_solo_salen_los_gastos_del_periodo(sesion):
    gastos.registrar(sesion, "De hoy", "1000", fecha=HOY)
    gastos.registrar(sesion, "Del mes pasado", "2000", fecha=HACE_UN_MES)

    assert gastos.total(gastos.listar(sesion, HOY, HOY)) == Decimal("1000")
    assert gastos.total(gastos.listar(sesion, HACE_UN_MES, HOY)) == Decimal("3000")


def test_se_puede_filtrar_por_categoria(sesion):
    gastos.registrar(sesion, "Vidrio", "100000", categoria="MATERIALES")
    gastos.registrar(sesion, "Arriendo", "900000", categoria="ARRIENDO")

    solo_arriendo = gastos.listar(sesion, HOY, HOY, categoria="ARRIENDO")
    assert [g.descripcion for g in solo_arriendo] == ["Arriendo"]


def test_el_reparto_por_categoria_va_de_mayor_a_menor(sesion):
    gastos.registrar(sesion, "Vidrio", "100000", categoria="MATERIALES")
    gastos.registrar(sesion, "Arriendo", "900000", categoria="ARRIENDO")
    gastos.registrar(sesion, "Perfil", "500000", categoria="MATERIALES")

    reparto = gastos.por_categoria(gastos.listar(sesion, HOY, HOY))
    assert list(reparto) == [CategoriaGasto.ARRIENDO, CategoriaGasto.MATERIALES]
    assert reparto[CategoriaGasto.MATERIALES] == Decimal("600000")


def test_se_puede_saber_cuanto_se_compro_de_un_material(sesion, perfil):
    gastos.registrar(sesion, "Tres tiras", "216000", material_id=perfil.id)
    gastos.registrar(sesion, "Dos tiras más", "144000", material_id=perfil.id)
    gastos.registrar(sesion, "Café", "8000", categoria="OTRO")

    reparto = gastos.por_material(gastos.listar(sesion, HOY, HOY))
    assert reparto == {"Perfil marco": Decimal("360000")}


def test_no_se_borra_un_material_con_gastos_asociados(sesion, perfil):
    from sqlalchemy.exc import IntegrityError

    gastos.registrar(sesion, "Compra", "100000", material_id=perfil.id)
    sesion.delete(perfil)
    with pytest.raises(IntegrityError):
        sesion.flush()


# --- caja ------------------------------------------------------------------


@pytest.fixture
def con_una_venta(sesion, perfil):
    parametros.asegurar(sesion)
    producto = maestros.crear_producto(sesion, "Ventana fija")
    maestros.definir_receta(sesion, producto, [LineaNueva(perfil.id, "2 * (ancho + alto)")])
    cliente = clientes.crear(sesion, "Doña Rosa")
    # Un trabajo grande a propósito: los abonos de las pruebas de abajo tienen que
    # caber dentro del total, porque el sistema no deja cobrar de más.
    return cotizaciones.crear(
        sesion, cliente.id, [Renglon(producto.id, "2.00", "2.00", cantidad=10)]
    )


def test_el_trabajo_de_prueba_alcanza_para_los_abonos(sesion, con_una_venta):
    """Si esto falla, las pruebas de abajo fallan por la razón equivocada."""
    assert con_una_venta.total > Decimal("500000")


def test_la_caja_separa_lo_que_entro_por_cada_medio(sesion, con_una_venta):
    cotizaciones.registrar_pago(sesion, con_una_venta, "100000", medio="EFECTIVO")
    cotizaciones.registrar_pago(sesion, con_una_venta, "50000", medio="TRANSFERENCIA")
    cotizaciones.registrar_pago(sesion, con_una_venta, "20000", medio="EFECTIVO")

    resumen = caja.resumen(sesion, HOY, HOY)
    assert resumen.ingresos == Decimal("170000")
    assert resumen.ingresos_por_medio[MedioPago.EFECTIVO] == Decimal("120000")
    assert resumen.ingresos_por_medio[MedioPago.TRANSFERENCIA] == Decimal("50000")
    # El de mayor monto va primero, que es como se lee un reparto.
    assert list(resumen.ingresos_por_medio)[0] == MedioPago.EFECTIVO


def test_la_caja_resta_los_gastos(sesion, con_una_venta):
    cotizaciones.registrar_pago(sesion, con_una_venta, "300000")
    gastos.registrar(sesion, "Perfilería", "120000")

    resumen = caja.resumen(sesion, HOY, HOY)
    assert resumen.ingresos == Decimal("300000")
    assert resumen.egresos == Decimal("120000")
    assert resumen.diferencia == Decimal("180000")


def test_la_caja_puede_dar_negativa(sesion):
    """Una semana de compras sin cobros: el dueño necesita verlo."""
    gastos.registrar(sesion, "Compra grande de aluminio", "2000000")
    assert caja.resumen(sesion, HOY, HOY).diferencia == Decimal("-2000000")


def test_la_caja_de_un_periodo_vacio_no_falla(sesion):
    resumen = caja.resumen(sesion, AYER, AYER)
    assert resumen.ingresos == Decimal("0")
    assert resumen.egresos == Decimal("0")
    assert resumen.ingresos_por_medio == {}
