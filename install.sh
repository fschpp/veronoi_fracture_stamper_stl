#!/bin/sh
# Instala el lanzador y el ícono del usuario. Ejecutar con el entorno virtual activado.
set -e
cd "$(dirname "$0")"
exe=$(command -v pdovoro) || { echo "no se encontró pdovoro: activar el entorno e instalar con pip" >&2; exit 1; }
datos="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$datos/applications" "$datos/icons/hicolor/scalable/apps"
sed "s|^Exec=.*|Exec=\"$exe\"|" data/pdovoro.desktop > "$datos/applications/pdovoro.desktop"
cp data/pdovoro.svg "$datos/icons/hicolor/scalable/apps/"
echo "instalado: $datos/applications/pdovoro.desktop"
