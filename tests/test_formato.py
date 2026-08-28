"""Cómo se ven los números. Lo que muestra la pantalla y lo que sale en el PDF."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from vidrieria.core.formato import cantidad, fecha_corta, fecha_larga, pesos, porcentaje


def test_los_pesos_van_con_punto_de_miles_y_sin_centavos():
    assert pesos(Decimal("444036.60")) == "$ 444.037"
    assert pesos(Decimal("1234567")) == "$ 1.234.567"
    assert pesos(0) == "$ 0"


def test_las_cantidades_no_arrastran_ceros():
    assert cantidad(Decimal("11.8800")) == "11,88"
    assert cantidad(Decimal("8.0000")) == "8"
    assert cantidad(Decimal("0.5000")) == "0,5"


def test_los_porcentajes_se_muestran_como_los_lee_la_gente():
    assert porcentaje(Decimal("0.19")) == "19 %"
    assert porcentaje(Decimal("0.35")) == "35 %"


def test_las_fechas_van_en_español():
    assert fecha_larga(date(2026, 8, 28)) == "28 de agosto de 2026"
    assert fecha_corta(date(2026, 8, 28)) == "28/08/2026"


# --- leer números escritos por una persona ---------------------------------

def test_lee_miles_con_punto():
    from vidrieria.core.formato import a_numero

    assert a_numero("12.000") == Decimal("12000")
    assert a_numero("1.234.567") == Decimal("1234567")
    assert a_numero("12000") == Decimal("12000")


def test_lee_decimales_con_coma():
    from vidrieria.core.formato import a_numero

    assert a_numero("0,05") == Decimal("0.05")
    assert a_numero("12.500,50") == Decimal("12500.50")


def test_lee_decimales_con_punto_cuando_no_son_miles():
    from vidrieria.core.formato import a_numero

    assert a_numero("1.20") == Decimal("1.20")
    assert a_numero("0.5") == Decimal("0.5")
    assert a_numero("2.7500") == Decimal("2.7500")


def test_rechaza_lo_que_no_es_numero():
    from vidrieria.core.formato import NumeroInvalido, a_numero

    for malo in ("", "   ", "doce mil", "12a", "1,2,3"):
        try:
            a_numero(malo)
        except NumeroInvalido:
            continue
        raise AssertionError(f"«{malo}» debería haber sido rechazado")
