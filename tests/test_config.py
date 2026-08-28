"""La configuración es lo primero que puede romperse en otra máquina."""

from __future__ import annotations

from vidrieria.config import cargar_config, construir_url


def test_url_por_defecto_apunta_a_postgres_local():
    url = construir_url("vidrieria_dev", usuario="pepito")
    assert url == "postgresql+psycopg://pepito@localhost:5432/vidrieria_dev"


def test_la_variable_de_entorno_manda(monkeypatch):
    monkeypatch.setenv("VIDRIERIA_DB_URL", "postgresql+psycopg://otro@localhost/otra")
    cargar_config.cache_clear()

    assert cargar_config().url_base_datos == "postgresql+psycopg://otro@localhost/otra"

    cargar_config.cache_clear()


def test_sin_variable_arma_una_url_local_valida(monkeypatch):
    monkeypatch.delenv("VIDRIERIA_DB_URL", raising=False)
    monkeypatch.delenv("VIDRIERIA_DB_NOMBRE", raising=False)
    cargar_config.cache_clear()

    url = cargar_config().url_base_datos
    assert url.startswith("postgresql+psycopg://")
    assert "@localhost:5432/" in url

    cargar_config.cache_clear()
