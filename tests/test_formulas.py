"""El evaluador de fórmulas: lo que el vidriero escribe, convertido en número.

Dos cosas se prueban aquí. Que calcule bien —con Decimal, no con float— y que
rechace todo lo que no sea aritmética, porque ese texto viene de una pantalla.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from vidrieria.core.formulas import FormulaInvalida, evaluar, validar, variables_usadas

VENTANA = {"ancho": "1.20", "alto": "1.50", "naves": "2"}


# --- cálculo ---------------------------------------------------------------

def test_perimetro_de_marco():
    assert evaluar("2 * (ancho + alto)", VENTANA) == Decimal("5.40")


def test_area_de_vidrio():
    assert evaluar("ancho * alto", VENTANA) == Decimal("1.8000")


def test_usa_una_variable_del_producto():
    assert evaluar("2 * naves", VENTANA) == Decimal("4")


def test_el_resultado_no_arrastra_error_de_coma_flotante():
    """Con float, 0.1 + 0.2 da 0.30000000000000004 y el total no cuadra."""
    assert evaluar("0.1 + 0.2", VENTANA) == Decimal("0.3")


def test_techo_para_lo_que_se_compra_entero():
    assert evaluar("techo(ancho * alto)", VENTANA) == Decimal("2")


def test_redondear_sube_el_cinco():
    assert evaluar("redondear(2.345, 2)", VENTANA) == Decimal("2.35")


def test_minimo_para_el_metro_cuadrado_facturable():
    assert evaluar("maximo(ancho * alto, 0.5)", VENTANA) == Decimal("1.8000")
    assert evaluar("maximo(0.2 * 0.3, 0.5)", VENTANA) == Decimal("0.5")


# --- rechazos --------------------------------------------------------------

def test_rechaza_una_medida_que_no_existe():
    with pytest.raises(FormulaInvalida) as error:
        evaluar("2 * hojas", VENTANA)
    assert "hojas" in str(error.value)


def test_rechaza_importar_modulos():
    with pytest.raises(FormulaInvalida):
        evaluar("__import__('os').system('ls')", VENTANA)


def test_rechaza_acceder_a_atributos():
    with pytest.raises(FormulaInvalida):
        evaluar("ancho.__class__", VENTANA)


def test_rechaza_funciones_no_autorizadas():
    with pytest.raises(FormulaInvalida) as error:
        evaluar("abs(-3)", VENTANA)
    assert "abs" in str(error.value)


def test_rechaza_comparaciones():
    """Un 'si...' no se resuelve agrandando el evaluador. Ver decisiones, punto 6."""
    with pytest.raises(FormulaInvalida):
        evaluar("ancho > 2", VENTANA)


def test_rechaza_sintaxis_rota():
    with pytest.raises(FormulaInvalida):
        evaluar("2 * (ancho +", VENTANA)


def test_rechaza_formula_vacia():
    with pytest.raises(FormulaInvalida):
        evaluar("   ", VENTANA)


def test_rechaza_division_por_cero():
    with pytest.raises(FormulaInvalida) as error:
        evaluar("ancho / 0", VENTANA)
    assert "cero" in str(error.value)


def test_rechaza_potencias_que_cuelgan_el_programa():
    """9**9**9 tumbaría la aplicación en plena venta."""
    with pytest.raises(FormulaInvalida):
        evaluar("9 ** 9 ** 9", VENTANA)


def test_permite_una_potencia_razonable():
    assert evaluar("ancho ** 2", VENTANA) == Decimal("1.4400")


# --- validación al guardar la receta ---------------------------------------

def test_validar_acepta_una_formula_buena():
    validar("2 * alto * naves", variables=["naves"])


def test_validar_rechaza_una_variable_no_declarada():
    with pytest.raises(FormulaInvalida) as error:
        validar("2 * alto * naves", variables=[])
    assert "naves" in str(error.value)


def test_validar_no_necesita_medidas_reales():
    """Se llama al guardar la receta, cuando todavía no hay cotización."""
    validar("ancho * alto")


def test_cantidad_no_es_una_variable_de_formula():
    """El motor multiplica por la cantidad; si además se pudiera escribir en la
    fórmula, el consumo se contaría dos veces."""
    with pytest.raises(FormulaInvalida):
        validar("ancho * alto * cantidad")


def test_variables_usadas_ignora_los_nombres_de_funcion():
    assert variables_usadas("techo(ancho * naves)") == {"ancho", "naves"}


# --- nombres de variables de producto --------------------------------------

def test_acepta_un_nombre_de_variable_normal():
    from vidrieria.core.formulas import validar_nombre_variable

    assert validar_nombre_variable("  naves ") == "naves"


def test_rechaza_nombres_que_no_se_pueden_escribir_en_una_formula():
    from vidrieria.core.formulas import validar_nombre_variable

    for malo in ("2naves", "número de naves", "", "  ", "class"):
        with pytest.raises(FormulaInvalida):
            validar_nombre_variable(malo)


def test_rechaza_nombres_reservados():
    from vidrieria.core.formulas import validar_nombre_variable

    for reservado in ("ancho", "alto", "cantidad", "techo", "maximo"):
        with pytest.raises(FormulaInvalida):
            validar_nombre_variable(reservado)
