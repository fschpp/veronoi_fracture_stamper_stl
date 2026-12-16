# PROGRESS

Rama: `main` · Última actualización: 2026-12-16

## Current Focus
La cadena completa funciona por línea de comandos (T00 a T11). La interfaz GTK 4 (T12) está hecha; sigue T13.

## Todo List
### [ ] Todo
- [ ] T13: empaquetado, `calibracion.py` (`--cubo`, `--prueba-F`) y lista de verificación física
- [ ] Tests propios de T08, T09 y T10 (hoy solo cubiertos por `tests/test_pipeline.py`)
### [/] In Progress
- (nada)
### [x] Done
- [x] T00 a T07
- [x] T08 película PDF y T09 3MF (código del plan)
- [x] T10 mapa de armado
- [x] T11 pipeline y `pdovoro-cli`
- [x] T12 interfaz GTK 4 (`pdovoro`)

## Latest Blockers/Discoveries
- `pytest -q`: 44 passed; `xvfb-run -a python -m pdovoro.gui --autotest` sale con 0 (GTK 4.14). Sedán a 150 mm: 63 fragmentos, 2 hojas [43, 20] (el plan dice [41, 22], medido sin normalizar).
- Con la malla normalizada, la pieza 5.2 (arista de 9e-9 mm) y `nucleo_b` (arista pellizcada) salían abiertas al recargar. `tmf.limpiar` suma dos respaldos: soldar a 1e-6 mm y separar vértices coincidentes 1e-5 mm.
- Sin probar: abrir los 3MF en un laminador, imprimir, PDO con texturas.
- La sesión de Claude no tenía credenciales de GitHub: los commits se entregan como bundle.
