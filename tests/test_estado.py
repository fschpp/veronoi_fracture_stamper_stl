from pdovoro.gui.estado import Estado, validar
from pdovoro.parametros import Parametros


def test_guardar_y_recargar(tmp_path):
    e = Estado(tmp_path / 'c.json')
    assert e.p == Parametros()
    e.p.tamano_mm, e.p.hoja = 120.0, (100.0, 150.0)
    e.guardar()
    assert Estado(tmp_path / 'c.json').p == e.p


def test_corrupto(tmp_path):
    for texto in ('{', '[1]', '{"nada": 1}', '{"espesor": "x"}', '{"espesor": -1}'):
        (tmp_path / 'c.json').write_text(texto)
        assert Estado(tmp_path / 'c.json').p == Parametros()


def test_validar():
    assert not validar(Parametros())
    for mal in ({'tamano_mm': 0}, {'espesor': 0}, {'holgura': -1}, {'radio_semilla': 5}):
        assert validar(Parametros(**mal))
