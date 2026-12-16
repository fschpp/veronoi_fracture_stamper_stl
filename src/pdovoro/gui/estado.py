"""Lógica de la interfaz sin gi: parámetros, configuración y validación."""
import json
from pathlib import Path

from ..parametros import Parametros


class Estado:
    def __init__(self, config):
        self.config = Path(config)
        self.p = Parametros()
        self.carpeta = str(Path.home() / 'pdovoro_salida')
        try:
            d = json.loads(self.config.read_text(encoding='utf-8'))
            carpeta = str(d.pop('carpeta', self.carpeta))
            base = Parametros().a_dict()
            p = Parametros(**{k: type(base[k])(v) for k, v in d.items()})
            if not validar(p):
                self.p, self.carpeta = p, carpeta
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass                                   # sin configuración o corrupta: valores por defecto

    def guardar(self):
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(json.dumps({**self.p.a_dict(), 'carpeta': self.carpeta}), encoding='utf-8')


def validar(p):
    reglas = ((p.tamano_mm > 0, 'el tamaño debe ser mayor que 0'),
              (p.espesor > 0, 'el espesor debe ser mayor que 0'),
              (p.holgura >= 0, 'la holgura no puede ser negativa'),
              (p.radio_semilla >= p.ancho_min, 'el radio de semilla no puede ser menor que el ancho mínimo'))
    return [msg for ok, msg in reglas if not ok]
