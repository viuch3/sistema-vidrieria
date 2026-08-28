#!/usr/bin/env bash
# Piezas compartidas por los scripts. No se ejecuta solo: se incluye con "source".

# Deja los binarios de Postgres.app en el PATH sin tocar la configuración del sistema.
buscar_postgres() {
    for app in /Applications/Postgres.app "$HOME/Applications/Postgres.app"; do
        if [ -d "$app/Contents/Versions/latest/bin" ]; then
            export PATH="$app/Contents/Versions/latest/bin:$PATH"
            return 0
        fi
    done
    return 1
}

# Busca un Python 3.12 de verdad, comprobando la versión en vez del nombre.
buscar_python312() {
    local candidato
    for candidato in \
        /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 \
        /opt/homebrew/bin/python3.12 \
        /usr/local/bin/python3.12 \
        "$(command -v python3.12 2>/dev/null || true)" \
        "$(command -v python3 2>/dev/null || true)"
    do
        if [ -n "$candidato" ] && [ -x "$candidato" ] &&
           "$candidato" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>/dev/null
        then
            echo "$candidato"
            return 0
        fi
    done
    return 1
}

explicar_falta_de_python() {
    echo "✗  No encontré Python 3.12 en esta Mac."
    echo
    echo "   Descarga el INSTALADOR (.pkg), no el código fuente (.tgz):"
    echo "     https://www.python.org/ftp/python/3.12.10/python-3.12.10-macos11.pkg"
    echo
    echo "   3.12.10 es la última 3.12 con instalador binario. Es universal2 (sirve en"
    echo "   Intel y en Apple Silicon) y funciona desde macOS 10.13."
}

nombre_base() { echo "${VIDRIERIA_DB_NOMBRE:-vidrieria_dev}"; }
