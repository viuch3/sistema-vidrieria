#!/usr/bin/env bash
# Congela las versiones exactas que hoy funcionan, para instalar lo mismo en la Mac
# del cliente. Sin esto, una versión nueva de cualquier dependencia puede entrar sin
# avisar el día de la instalación.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -x .venv/bin/pip ] || { echo "✗ Falta el entorno. Corre antes preparar_entorno.command"; exit 1; }

./.venv/bin/pip freeze --exclude-editable | grep -v "^sistema-vidrieria" > requirements-bloqueado.txt

echo "✓ requirements-bloqueado.txt con $(grep -c "" requirements-bloqueado.txt) paquetes"
echo "  Revísalo y súbelo al repositorio: es parte de lo que hace repetible la instalación."
