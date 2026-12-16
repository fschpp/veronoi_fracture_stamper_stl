# pdovoro

Impresión a color por fractura Voronoi desde Pepakura (.pdo). En desarrollo.

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

| Tarea | Estado |
| --- | --- |
| T00 a T11 | hechas y probadas sobre el sedán P2705 |
| T12 (GTK 4) y T13 (empaquetado, calibración) | pendientes |

```
pdovoro-cli tests/fixtures/P2705.pdo -o salida
```

Ver `PROGRESS.md`.

Licencia: GPL-3.0-or-later.
