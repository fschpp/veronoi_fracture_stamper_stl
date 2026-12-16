# pdovoro

Impresión a color por fractura Voronoi desde Pepakura (.pdo). En desarrollo.

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

| Tarea | Estado |
| --- | --- |
| T00 a T07 | hechas y probadas; la cadena completa corre sobre el sedán P2705 |
| T08 a T13 | pendientes: falta esa parte del plan |

El modelo de prueba no está en el repo: copiar `P2705.pdo` a `tests/fixtures/`
(sin él, sus pruebas se saltan).

Licencia: GPL-3.0-or-later.
