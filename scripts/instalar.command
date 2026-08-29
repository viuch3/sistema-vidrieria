#!/usr/bin/env bash
# Instala el sistema en la máquina del cliente. Doble clic desde Finder.
#
# Deja el programa listo para usar y dos accesos en el Escritorio: uno para abrirlo y
# otro para respaldar. Requiere internet una sola vez, para bajar las dependencias.
set -euo pipefail
cd "$(dirname "$0")/.."
PROYECTO="$(pwd)"
source scripts/_comun.sh

echo "Sistema Vidriería · instalación"
echo "==============================="
echo
echo "Esta máquina:"
echo "   $(sw_vers -productName 2>/dev/null || echo macOS) $(sw_vers -productVersion 2>/dev/null || echo '?')  ·  $(uname -m)"
echo

echo "1/6  Python 3.12…"
if ! PY="$(buscar_python312)"; then
    explicar_falta_de_python
    exit 1
fi
echo "     ✓ $("$PY" -V)"

echo "2/6  Postgres.app…"
if ! buscar_postgres || ! command -v createdb >/dev/null 2>&1; then
    echo "     ✗ No lo encontré."
    echo "       1. Descarga Postgres.app de https://postgresapp.com"
    echo "       2. Arrástrala a Aplicaciones y ábrela"
    echo "       3. Pulsa 'Initialize'"
    echo "       4. Vuelve a ejecutar este instalador"
    exit 1
fi
echo "     ✓ $(postgres --version 2>/dev/null || echo 'PostgreSQL')"

# Este instalador es para la máquina del cliente. Si se ejecuta en el equipo de
# desarrollo, reemplaza la instalación editable por una copia fija y los cambios en
# src/ dejan de verse al ejecutar el programa, que es un desconcierto difícil de
# diagnosticar.
if [ -x .venv/bin/python ]; then
    UBICACION="$(./.venv/bin/python -c 'import os, vidrieria; print(os.path.dirname(vidrieria.__file__))' 2>/dev/null || true)"
    if [ "$UBICACION" = "$PROYECTO/src/vidrieria" ]; then
        echo "⚠  Este parece el equipo de desarrollo: el proyecto está instalado en"
        echo "   modo editable. Si sigo, se reemplaza por una copia fija y lo que"
        echo "   edites en src/ dejará de verse al abrir el programa."
        echo
        echo "   Para el entorno de desarrollo usa: ./scripts/preparar_entorno.command"
        echo
        printf "   Escribe SI para instalar de todos modos: "
        read -r respuesta
        [ "$respuesta" = "SI" ] || { echo "Cancelado."; exit 0; }
    fi
fi

echo "3/6  Entorno e instalación de dependencias (tarda: PySide6 pesa)…"
[ -d .venv ] || "$PY" -m venv .venv
./.venv/bin/python -m pip install --quiet --upgrade pip
# Si hay versiones congeladas se usan esas: el objetivo es que en esta máquina quede
# exactamente lo mismo que ya se probó, no lo más nuevo que haya hoy en PyPI.
if [ -f requirements-bloqueado.txt ]; then
    echo "     · usando las versiones congeladas de requirements-bloqueado.txt"
    ./.venv/bin/python -m pip install --quiet -r requirements-bloqueado.txt || true
fi

if ! ./.venv/bin/python -m pip install --quiet .; then
    echo "     ✗ No se pudieron instalar las dependencias."
    echo "       Casi siempre es falta de internet. Conecta la máquina y reintenta."
    exit 1
fi
echo "     ✓ instaladas"

echo "4/6  Base de datos…"
BASE="$(nombre_base)"
if createdb "$BASE" 2>/dev/null; then
    echo "     ✓ base '$BASE' creada"
else
    echo "     · la base '$BASE' ya existía"
fi

echo "5/6  Tablas…"
./.venv/bin/alembic upgrade head >/dev/null
echo "     ✓ al día"

echo "6/6  Accesos en el Escritorio…"
ESCRITORIO="$HOME/Desktop"

cat > "$ESCRITORIO/Vidriería.command" <<LANZADOR
#!/usr/bin/env bash
cd "$PROYECTO"
exec ./.venv/bin/vidrieria
LANZADOR

cat > "$ESCRITORIO/Respaldo Vidriería.command" <<LANZADOR
#!/usr/bin/env bash
cd "$PROYECTO"
exec ./scripts/respaldo.command
LANZADOR

chmod +x "$ESCRITORIO/Vidriería.command" "$ESCRITORIO/Respaldo Vidriería.command"
echo "     ✓ 'Vidriería' y 'Respaldo Vidriería'"

echo
echo "Listo. Abre el programa con el acceso 'Vidriería' del Escritorio."
echo
echo "La primera vez, macOS puede decir que no puede verificar el archivo:"
echo "clic derecho sobre el acceso → Abrir → Abrir. Solo la primera vez."
echo
echo "Para cargar datos de ejemplo y probar:"
echo "   ./.venv/bin/python scripts/datos_ejemplo.py"
