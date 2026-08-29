"""Saldos y abonos: la plata que se queda en la calle."""

from __future__ import annotations

from decimal import Decimal

import pytest

from vidrieria.core.cartera import (
    PagoInvalido,
    anticipo_minimo,
    cubre_anticipo,
    resumir,
    validar_abono,
)

TOTAL = Decimal("444037")


def test_sin_abonos_se_debe_todo():
    resumen = resumir(TOTAL, [])
    assert resumen.pagado == Decimal("0")
    assert resumen.saldo == TOTAL
    assert not resumen.esta_pagado


def test_suma_varios_abonos():
    resumen = resumir(TOTAL, [Decimal("200000"), Decimal("44037")])
    assert resumen.pagado == Decimal("244037")
    assert resumen.saldo == Decimal("200000")


def test_queda_pagado_cuando_no_falta_nada():
    resumen = resumir(TOTAL, [TOTAL])
    assert resumen.saldo == Decimal("0")
    assert resumen.esta_pagado


def test_el_anticipo_del_cincuenta_por_ciento():
    mitad = resumir(TOTAL, [Decimal("222019")])
    assert cubre_anticipo(mitad, Decimal("0.5"))

    poquito = resumir(TOTAL, [Decimal("222018")])
    assert not cubre_anticipo(poquito, Decimal("0.5"))


def test_el_anticipo_pedido_es_exactamente_el_que_se_acepta():
    """La mitad de 444.037 es 222.018,5.

    Si se redondeara al peso más cercano, el sistema pediría 222.018 y después
    rechazaría ese mismo abono por faltar medio peso. Se redondea hacia arriba.
    """
    minimo = anticipo_minimo(TOTAL, Decimal("0.5"))
    assert minimo == Decimal("222019")
    assert cubre_anticipo(resumir(TOTAL, [minimo]), Decimal("0.5"))
    assert not cubre_anticipo(resumir(TOTAL, [minimo - 1]), Decimal("0.5"))


def test_un_trabajo_en_cero_nunca_cubre_anticipo():
    """Evita que un error de cálculo mande a producción algo sin cobrar."""
    assert not cubre_anticipo(resumir(Decimal("0"), []), Decimal("0.5"))


def test_no_se_registra_un_abono_de_cero_ni_negativo():
    resumen = resumir(TOTAL, [])
    for monto in (Decimal("0"), Decimal("-1000")):
        with pytest.raises(PagoInvalido):
            validar_abono(monto, resumen)


def test_no_se_cobra_de_mas_por_accidente():
    resumen = resumir(TOTAL, [Decimal("400000")])
    with pytest.raises(PagoInvalido) as error:
        validar_abono(Decimal("100000"), resumen)
    assert "mayor que el saldo" in str(error.value)


def test_se_puede_cobrar_de_mas_a_propósito():
    resumen = resumir(TOTAL, [Decimal("400000")])
    assert validar_abono(Decimal("100000"), resumen, permitir_exceso=True) == Decimal("100000")


def test_los_abonos_se_redondean_al_peso():
    """Nadie abona 1.000 pesos con 40 centavos."""
    assert validar_abono(Decimal("1000.4"), resumir(TOTAL, [])) == Decimal("1000")
    assert validar_abono(Decimal("1000.5"), resumir(TOTAL, [])) == Decimal("1001")
