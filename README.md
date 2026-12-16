# pdovoro

Impresión a color por fractura Voronoi desde Pepakura (.pdo). En desarrollo.

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

| Tarea | Estado |
| --- | --- |
| T00 a T14 | hechas y probadas sobre el sedán P2705 |
| Verificación física | pendiente |

```
pdovoro-cli tests/fixtures/P2705.pdo -o salida
```

Las partes del modelo que se atraviesan o se tocan se unen antes de cortar; con
`--sin-unir` se cortan tal como vienen.

Interfaz gráfica (PyGObject del sistema):

```
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 python3-venv
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e '.[dev]'
pdovoro
```

`./install.sh` (con el entorno activado) agrega el lanzador al menú.

Al abrir un .pdo, la pestaña **Vista 3D** muestra el modelo con sus texturas (o los colores de material si no tiene) para revisarlo antes de generar: arrastrar con el botón izquierdo gira, con el derecho o el central mueve, la rueda hace zoom y el doble clic restablece la vista.

## Verificación física (Bambu Studio, A1)

Hacerla en este orden y anotar los resultados.

1. `pdovoro-cli --prueba-F 40 -o salida_F`
2. Imprimir `pelicula.pdf` en la láser al 100 %, sin ajustar, y cortar por la línea punteada. Las cruces deben estar a 196 × 226,5 mm (±0,3).
3. Imprimir `marcas.3mf`. En cada 3MF, llevar el objeto al X, Y que indica `posiciones.txt`, sin usar el acomodo automático (tecla A).
4. Sin retirar la placa, apoyar la película con el tóner hacia arriba, haciendo coincidir sus cruces con las impresas.
5. Imprimir `banda.3mf` para sujetar la película y después `hoja1.3mf`.
6. Transferir: la F debe verse legible y no espejada desde fuera (en el PDF se ve espejada, es correcto).
7. Juntas de 0,3 mm o menos y desfase del dibujo entre vecinas de 0,5 mm o menos. Si no, ajustar la holgura (0,10 a 0,25) o el sangrado.
8. Recién entonces, el sedán de 150 mm.

Licencia: GPL-3.0-or-later (el lector PDO es un port de rodrigorc/papercraft).

Ver `PROGRESS.md`.

Licencia: GPL-3.0-or-later.
