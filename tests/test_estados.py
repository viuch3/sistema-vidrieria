"""Los pasos del tablero. Reglas que deben valer igual en la interfaz y fuera de ella."""

from __future__ import annotations

import pytest

from vidrieria.core.estados import (
    EN_EL_TABLERO,
    Estado,
    TransicionInvalida,
    es_terminal,
    exigir_paso,
    puede_pasar,
    siguientes,
)


def test_el_camino_normal_de_un_trabajo():
    camino = [
        Estado.BORRADOR,
        Estado.ENVIADA,
        Estado.APROBADA,
        Estado.EN_PRODUCCION,
        Estado.EN_INSTALACION,
        Estado.ENTREGADA,
    ]
    for desde, hasta in zip(camino, camino[1:], strict=False):
        exigir_paso(desde, hasta)


def test_se_puede_devolver_a_borrador_antes_de_aprobar():
    exigir_paso(Estado.ENVIADA, Estado.BORRADOR)


def test_no_se_devuelve_una_vez_aprobada():
    with pytest.raises(TransicionInvalida):
        exigir_paso(Estado.APROBADA, Estado.BORRADOR)


def test_un_trabajo_puede_entregarse_sin_pasar_por_instalacion():
    """Hay clientes que recogen en el taller."""
    exigir_paso(Estado.EN_PRODUCCION, Estado.ENTREGADA)


def test_no_se_salta_de_cotizado_a_produccion():
    with pytest.raises(TransicionInvalida):
        exigir_paso(Estado.BORRADOR, Estado.EN_PRODUCCION)


def test_lo_entregado_no_se_mueve():
    assert es_terminal(Estado.ENTREGADA)
    with pytest.raises(TransicionInvalida) as error:
        exigir_paso(Estado.ENTREGADA, Estado.EN_PRODUCCION)
    assert "ya no se puede mover" in str(error.value)


def test_lo_anulado_no_revive():
    assert es_terminal(Estado.ANULADA)
    assert siguientes(Estado.ANULADA) == ()


def test_no_se_pasa_al_mismo_estado():
    with pytest.raises(TransicionInvalida) as error:
        exigir_paso(Estado.APROBADA, Estado.APROBADA)
    assert "ya está" in str(error.value)


def test_se_puede_anular_mientras_no_este_en_produccion():
    for estado in (Estado.BORRADOR, Estado.ENVIADA, Estado.APROBADA):
        assert puede_pasar(estado, Estado.ANULADA)
    assert not puede_pasar(Estado.EN_PRODUCCION, Estado.ANULADA)


def test_el_mensaje_de_error_dice_las_opciones():
    with pytest.raises(TransicionInvalida) as error:
        exigir_paso(Estado.BORRADOR, Estado.ENTREGADA)
    assert "Enviada al cliente" in str(error.value)


def test_todos_los_estados_tienen_transiciones_declaradas():
    """Un estado nuevo sin transiciones haría reventar el tablero al abrirlo."""
    for estado in Estado:
        assert siguientes(estado) is not None


def test_el_tablero_solo_muestra_trabajos_en_curso():
    assert Estado.BORRADOR not in EN_EL_TABLERO
    assert Estado.ENTREGADA not in EN_EL_TABLERO
    assert Estado.EN_PRODUCCION in EN_EL_TABLERO
