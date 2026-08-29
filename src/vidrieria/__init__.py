"""Sistema de gestión para carpintería de aluminio y vidrio."""

from importlib.metadata import PackageNotFoundError, version as _version

try:
    #: Una sola fuente de verdad: la versión vive en pyproject.toml.
    __version__ = _version("sistema-vidrieria")
except PackageNotFoundError:  # ejecutado sin instalar, p. ej. desde el repositorio
    __version__ = "0.0.0+local"
