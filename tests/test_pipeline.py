import pytest

from conftest import cubo_modelo
from pdovoro.cli import main
from pdovoro.errores import ErrorEntrada
from pdovoro.parametros import Parametros
from pdovoro.pipeline import Cancelado, analizar_modelo, ejecutar, generar
from pdovoro.tmf import verificar_3mf

PDO = 'tests/fixtures/P2705.pdo'


def test_cubo(tmp_path):
    p = Parametros(tamano_mm=40)
    r = generar(analizar_modelo(cubo_modelo(40), p), p, tmp_path)
    assert r.informe['caras_incluidas'] == 5 and r.informe['sin_dibujo_max_pct'] == 0
    for f in r.archivos:
        if f.endswith('.3mf'):
            assert not verificar_3mf(f)['malas']


def test_p2705(tmp_path):
    r = ejecutar(PDO, Parametros(), tmp_path)
    i = r.informe
    assert i['fragmentos'] == 63 and i['hojas'] == 2 and i['sin_dibujo_max_pct'] == 0
    assert i['solape_fragmentos_mm3'] < 1e-3 and 1.4 < i['holgura_pct'] < 1.7
    for f in r.archivos:
        if f.endswith('.3mf'):
            assert not verificar_3mf(f)['malas']


def test_topes_y_cancelar(tmp_path):
    with pytest.raises(ErrorEntrada):
        ejecutar(PDO, Parametros(max_caras=10), tmp_path)
    with pytest.raises(Cancelado):
        ejecutar(PDO, Parametros(), tmp_path, cancelar=lambda: True)
    assert not list(tmp_path.iterdir())


def test_cli_error(tmp_path):
    malo = tmp_path / 'x.pdo'
    malo.write_bytes(b'basura')
    assert main([str(malo), '-o', str(tmp_path / 's')]) == 1


def test_prueba_F(tmp_path):
    assert main(['--prueba-F', '40', '-o', str(tmp_path)]) == 0
    assert (tmp_path / 'pelicula.pdf').exists() and (tmp_path / 'hoja1.3mf').exists()
