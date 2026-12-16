from dataclasses import dataclass, asdict

@dataclass
class Parametros:
    tamano_mm: float = 150.0          # mayor dimensión del modelo
    arriba: str = '+Y'                # eje vertical del PDO: '+Y' o '+Z'
    base_nz: float = -0.3             # caras con n.Z < base_nz no se imprimen (base)
    espesor: float = 3.0
    holgura: float = 0.15
    sangrado: float = 1.0
    hoja: tuple = (190.0, 220.0)
    fracturar: str = 'todas'          # 'todas' | 'solo_grandes' | 'ninguna'
    area_solo_grandes: float = 1500.0 # mm2, para 'solo_grandes'
    radio_semilla: float = 25.0
    ancho_min: float = 12.0
    lloyd: int = 2
    semilla_azar: int = 7
    nucleo: bool = True
    ppp: int = 300
    zona_rotulo: float = 4.0
    max_caras: int = 150              # tope de caras incluidas
    max_piezas: int = 300
    unir_partes: bool = True          # unir las partes que se atraviesan antes de cortar

    def a_dict(self):
        return asdict(self)
