# PROGRESS

Rama: `main` · Última actualización: 2026-12-16

## Current Focus
La cadena completa funciona por línea de comandos (T00 a T11). T00 a T14 hechas (T14: vista previa 3D texturizada en la GUI); sigue la verificación física (README) con Bambu Studio y una A1.

## Todo List
### [ ] Todo
- [ ] Verificación física, empezando por `--prueba-F 40`
### [/] In Progress
- (nada)
### [x] Done
- [x] T16 unir las partes que se atraviesan o se tocan antes de cortar (`unir.py`, activo por defecto, `--sin-unir` para desactivar); colores y UV salen del triángulo de origen
- [x] T15 registro de la película en la cama (`registro.py`): `marcas.3mf`, `banda.3mf`, `posiciones.txt` y línea de corte, tomado de `puzzle_transfer.py`; cada `hojaN.3mf` es un solo objeto en coordenadas de cama. Sin probar impreso
- [x] Tests propios de T08, T09 y T10 (`tests/test_exportadores.py`)
- [x] Probado con `.pdo` texturizados reales: la convención de `v` coincide con el PDF de Pepakura
- [x] T00 a T07
- [x] T08 película PDF y T09 3MF (código del plan)
- [x] T10 mapa de armado
- [x] T11 pipeline y `pdovoro-cli`
- [x] T12 interfaz GTK 4 (`pdovoro`)
- [x] T13 `install.sh`, `calibracion.py` y lista de verificación
- [x] T14 vista previa 3D texturizada: pestaña «Vista 3D» al abrir un .pdo (`vista3d.py`, `render3d.py`, `gui/vista_3d.py`), con `tests/test_vista3d.py`
- [x] Dependencias `networkx` y `lxml`; el usuario confirmó que la GUI exporta bien

## Latest Blockers/Discoveries
- Algunos `.pdo` terminan en un byte 0, la marca 9998 y 80 bytes en vez de 9999; el lector admite las dos formas.
- Los objetos desplegados enteros fuera de las hojas (p. ej. un logo) se omiten, con aviso.
- `manifold3d` 4.0.0 agota la memoria al restar la unión acumulada de regiones en un modelo real: se resta de a una.
- Un papercraft de 285 caras incluidas supera el tope de 150 y se rechaza, como está previsto.
- `pytest -q`: 44 passed; `xvfb-run -a python -m pdovoro.gui --autotest` sale con 0 (GTK 4.14). Sedán a 150 mm: 63 fragmentos, 2 hojas [43, 20] (el plan dice [41, 22], medido sin normalizar).
- Con la malla normalizada, la pieza 5.2 (arista de 9e-9 mm) y `nucleo_b` (arista pellizcada) salían abiertas al recargar. `tmf.limpiar` suma dos respaldos: soldar a 1e-6 mm y separar vértices coincidentes 1e-5 mm.
- Sin probar: abrir los 3MF en un laminador, imprimir, la vista 3D con un .pdo texturizado de verdad (el PDF de película sí se probó).
- Vista 3D, bug corregido: triángulos con UV colapsados o colineales daban `cairo.Error: invalid matrix (not invertible)` en `set_source`, que deja el contexto en error y el modelo desaparecía según el ángulo. Ahora esos triángulos se pintan planos (`matrices_textura` + comprobación previa en `render3d`). Ojo: `cairo.Matrix.invert()` actúa en el lugar.
- Vista 3D: cámara ortográfica y algoritmo del pintor con cairo (ordena por profundidad media y descarta caras traseras), así que en piezas muy cóncavas o con triángulos enormes puede haber errores de oclusión; es solo una vista previa. Texturas reducidas a 1024 px de lado y sombra en 12 niveles. ~90 ms por cuadro con ~2500 triángulos texturizados visibles. Se carga el modelo recién leído (antes de reparar), así se ve aunque el análisis falle.
- La sesión de Claude no tenía credenciales de GitHub: los commits se entregan como bundle.
