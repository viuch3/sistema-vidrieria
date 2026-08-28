"""Materiales, productos y recetas contra la base real."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from vidrieria.services import maestros, parametros
from vidrieria.services.maestros import DatosInvalidos, LineaNueva, VariableNueva


@pytest.fixture
def perfil(sesion):
    return maestros.crear_material(sesion, "Perfil marco", "PERFIL", "ML", "12000")


def test_los_parametros_se_crean_con_valores_de_arranque(sesion):
    parametros.asegurar(sesion)
    assert parametros.leer_decimal(sesion, "iva_pct") == Decimal("0.19")
    assert parametros.leer_entero(sesion, "vigencia_dias") == 15


def test_un_porcentaje_se_escribe_como_fraccion(sesion):
    parametros.asegurar(sesion)
    with pytest.raises(parametros.ParametroInvalido) as error:
        parametros.guardar(sesion, "iva_pct", "19")
    assert "0.19" in str(error.value)

    parametros.guardar(sesion, "iva_pct", "0,19")  # coma decimal, como se escribe aquí
    assert parametros.leer_decimal(sesion, "iva_pct") == Decimal("0.19")


def test_un_material_necesita_nombre(sesion):
    with pytest.raises(DatosInvalidos):
        maestros.crear_material(sesion, "   ", "PERFIL", "ML", "1000")


def test_no_se_repite_el_nombre_de_un_material(sesion, perfil):
    # crear_material ya hace flush, así que el choque salta ahí mismo.
    with pytest.raises(IntegrityError):
        maestros.crear_material(sesion, "Perfil marco", "PERFIL", "ML", "9000")


def test_un_material_no_se_borra_si_una_receta_lo_usa(sesion, perfil):
    producto = maestros.crear_producto(sesion, "Ventana fija")
    maestros.definir_receta(sesion, producto, [LineaNueva(perfil.id, "2 * (ancho + alto)")])

    sesion.delete(perfil)
    with pytest.raises(IntegrityError):
        sesion.flush()


def test_una_formula_rota_no_se_puede_guardar(sesion, perfil):
    producto = maestros.crear_producto(sesion, "Ventana rara")
    with pytest.raises(DatosInvalidos) as error:
        maestros.definir_receta(sesion, producto, [LineaNueva(perfil.id, "2 * hojas")])
    assert "Perfil marco" in str(error.value)
    assert "hojas" in str(error.value)


def test_la_formula_puede_usar_las_variables_del_producto(sesion, perfil):
    producto = maestros.crear_producto(sesion, "Corrediza")
    maestros.definir_variables(
        sesion, producto, [VariableNueva("naves", "Número de naves", 2, minimo=1, maximo=6)]
    )
    maestros.definir_receta(sesion, producto, [LineaNueva(perfil.id, "2 * alto * naves")])
    assert producto.receta[0].formula == "2 * alto * naves"


def test_una_variable_no_puede_llamarse_como_algo_del_sistema(sesion):
    producto = maestros.crear_producto(sesion, "Producto raro")
    with pytest.raises(Exception) as error:
        maestros.definir_variables(sesion, producto, [VariableNueva("ancho", "Ancho", 1)])
    assert "ancho" in str(error.value)


def test_el_valor_por_defecto_respeta_los_limites(sesion):
    producto = maestros.crear_producto(sesion, "Otro")
    with pytest.raises(DatosInvalidos):
        maestros.definir_variables(
            sesion, producto, [VariableNueva("naves", "Naves", 9, minimo=1, maximo=6)]
        )


def test_un_producto_sin_receta_no_se_guarda(sesion):
    producto = maestros.crear_producto(sesion, "Vacío")
    with pytest.raises(DatosInvalidos):
        maestros.definir_receta(sesion, producto, [])


def test_definir_la_receta_reemplaza_la_anterior(sesion, perfil):
    otro = maestros.crear_material(sesion, "Felpa", "INSUMO", "ML", "800")
    producto = maestros.crear_producto(sesion, "Ventana")
    maestros.definir_receta(sesion, producto, [LineaNueva(perfil.id, "ancho")])
    maestros.definir_receta(sesion, producto, [LineaNueva(otro.id, "alto")])

    assert len(producto.receta) == 1
    assert producto.receta[0].material_id == otro.id


def test_los_inactivos_no_salen_en_la_lista(sesion, perfil):
    maestros.desactivar_material(sesion, perfil)
    assert perfil not in maestros.listar_materiales(sesion)
    assert perfil in maestros.listar_materiales(sesion, incluir_inactivos=True)
