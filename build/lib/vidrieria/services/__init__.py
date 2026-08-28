"""Casos de uso: crear una cotización, aprobarla, registrar un abono.

Es la única capa que puede combinar `core`, `db` y `reports`. La interfaz llama aquí
y nunca directamente a la base de datos.
"""
