"""El motor de precios, comparado contra números que se pueden verificar a mano.

El caso base es una ventana corrediza de 2 naves, 1,20 × 1,50 m, dos unidades:

    Perfil marco    2*(ancho+alto) = 5,40 ml  ×2 = 10,80  +10% = 11,88 ml × 12.000 = 142.560
    Vidrio 4 mm     ancho*alto     = 1,80 m²  ×2 =  3,60   +5% =  3,78 m²  × 28.000 = 105.840
    Rodamiento      2*naves        = 4 u      ×2 =  8,00   +0% =  8,00 u   ×  3.500 =  28.000
                                                                        costo = 276.400
    margen 35 %  →  utilidad  96.740  →  precio sin IVA  373.140
    IVA 19 %     →  70.897 (70.896,60 redondeado al peso)  →  total  444.037
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from vidrieria.core.formulas import FormulaInvalida
from vidrieria.core.precios import (
    LineaReceta,
    MaterialCalculo,
    Parametros,
    calcular_item,
)

PERFIL = MaterialCalculo("Perfil marco", "ML", Decimal("12000"))
VIDRIO = MaterialCalculo("Vidrio 4 mm", "M2", Decimal("28000"), desperdicio_pct=Decimal("0.05"))
RODAMIENTO = MaterialCalculo("Rodamiento", "UNIDAD", Decimal("3500"), desperdicio_pct=Decimal("0"))

RECETA = [
    LineaReceta(PERFIL, "2 * (ancho + alto)"),
    LineaReceta(VIDRIO, "ancho * alto"),
    LineaReceta(RODAMIENTO, "2 * naves"),
]

MEDIDAS = {"ancho": "1.20", "alto": "1.50", "naves": "2"}

PARAMETROS = Parametros(
    margen_pct=Decimal("0.35"),
    iva_pct=Decimal("0.19"),
    desperdicio_pct=Decimal("0.10"),
)


def calcular(**extra):
    opciones = {"cantidad": 2, **extra}
    return calcular_item(RECETA, MEDIDAS, PARAMETROS, **opciones)


def test_el_costo_de_cada_material():
    costos = {consumo.material: consumo.costo for consumo in calcular().consumos}
    assert costos == {
        "Perfil marco": Decimal("142560.00"),
        "Vidrio 4 mm": Decimal("105840.00"),
        "Rodamiento": Decimal("28000.00"),
    }


def test_el_total_coincide_con_el_calculo_a_mano():
    resultado = calcular()
    assert resultado.costo_materiales == Decimal("276400.00")
    assert resultado.utilidad == Decimal("96740.00")
    assert resultado.precio_sin_iva == Decimal("373140.00")
    assert resultado.iva == Decimal("70897")
    assert resultado.total == Decimal("444037")


def test_todo_sale_en_pesos_enteros():
    """El peso colombiano no tiene centavos: ningún importe puede traerlos."""
    resultado = calcular()
    importes = [resultado.costo_materiales, resultado.utilidad, resultado.precio_sin_iva,
                resultado.iva, resultado.total]
    importes += [consumo.costo for consumo in resultado.consumos]
    for importe in importes:
        assert importe == importe.to_integral_value(), importe


def test_el_desglose_suma_exactamente_el_costo():
    """Un desglose impreso que no cuadra con su total destruye la confianza."""
    resultado = calcular()
    assert sum(c.costo for c in resultado.consumos) == resultado.costo_materiales


def test_el_desperdicio_del_material_le_gana_al_general():
    consumos = {c.material: c for c in calcular().consumos}
    assert consumos["Perfil marco"].desperdicio_pct == Decimal("0.10")  # el general
    assert consumos["Vidrio 4 mm"].desperdicio_pct == Decimal("0.05")  # el suyo
    assert consumos["Rodamiento"].desperdicio_pct == Decimal("0")      # sin desperdicio


def test_la_cantidad_multiplica_el_consumo():
    una = calcular_item(RECETA, MEDIDAS, PARAMETROS, cantidad=1)
    dos = calcular()
    assert dos.costo_materiales == una.costo_materiales * 2


def test_el_producto_puede_tener_su_propio_margen():
    resultado = calcular(margen_pct=Decimal("0.50"))
    assert resultado.utilidad == Decimal("138200.00")
    assert resultado.precio_sin_iva == Decimal("414600.00")


def test_el_metro_cuadrado_minimo_se_escribe_en_la_formula():
    """No es una función del motor: es aritmética que el vidriero escribe."""
    receta = [LineaReceta(VIDRIO, "maximo(ancho * alto, 0.5)")]
    chiquita = calcular_item(receta, {"ancho": "0.30", "alto": "0.40"}, PARAMETROS)
    assert chiquita.consumos[0].cantidad_neta == Decimal("0.5")


def test_una_formula_rota_dice_de_qué_material_es():
    receta = [LineaReceta(PERFIL, "2 * hojas")]
    with pytest.raises(FormulaInvalida) as error:
        calcular_item(receta, MEDIDAS, PARAMETROS)
    assert "Perfil marco" in str(error.value)
    assert "hojas" in str(error.value)


def test_no_se_cotiza_un_producto_sin_receta():
    with pytest.raises(ValueError):
        calcular_item([], MEDIDAS, PARAMETROS)


def test_no_se_cotizan_cero_unidades():
    with pytest.raises(ValueError):
        calcular_item(RECETA, MEDIDAS, PARAMETROS, cantidad=0)
