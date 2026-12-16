# pdovoro

Impresión a color por fractura Voronoi desde Pepakura (.pdo). En desarrollo.

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

| Tarea | Estado |
| --- | --- |
| T00 a T12 | hechas y probadas sobre el sedán P2705 |
| T13 (empaquetado, calibración) | pendientes |

```
pdovoro-cli tests/fixtures/P2705.pdo -o salida
```

Interfaz gráfica (PyGObject del sistema):

```
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 python3-venv
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e '.[dev]'
pdovoro
```

Ver `PROGRESS.md`.

Licencia: GPL-3.0-or-later.
