# pdovoro

Impresión a color por fractura Voronoi desde Pepakura (.pdo). En desarrollo.

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

| Tarea | Estado |
| --- | --- |
| T00 andamiaje y contratos | hecha; la prueba con P2705 se salta hasta agregar la referencia |
| T04 regiones y núcleo | hecha desde la descripción; probada con un cubo, no con P2705 |
| T05 fractura Voronoi | hecha; probada con la placa, no con P2705 |
| T06 arte de la película | hecha; probada con datos sintéticos |
| T01, T02, T03, T07 | pendientes: necesitan `archivo.7z` |
| T08 a T13 | pendientes: falta esa parte del plan |

Pendiente: descomprimir `archivo.7z` en `referencia/` y copiar `P2705.pdo` a `tests/fixtures/`.

Licencia: GPL-3.0-or-later.
