"""Pruebas sin red: las medidas sobre geometrías hechas a mano."""
import numpy as np
from shapely.geometry import box

from auditoria import medir


def test_desplazamiento_encuentra_el_corrimiento():
    caja = (0, 0, 40, 40)
    ofi = medir.mascara([box(10, 10, 20, 20), box(25, 5, 35, 15)], caja)
    otra = medir.mascara([box(12, 9, 22, 19), box(27, 4, 37, 14)], caja)  # 2 m al este, 1 m al sur
    d = medir.desplazamiento(ofi, otra)
    assert d["este_m"] == -2.0 and d["norte_m"] == 1.0
    assert d["iou_movida"] > 0.99 > d["iou_sin_mover"]


def test_desplazamiento_cero_si_coinciden():
    caja = (0, 0, 40, 40)
    m = medir.mascara([box(10, 10, 20, 20)], caja)
    assert medir.desplazamiento(m, m)["metros"] == 0


def test_mascara_vacia():
    assert not medir.mascara([], (0, 0, 10, 10)).any()


def test_fuente_legible():
    assert medir._fuente("Microsoft ML Buildings") == "Microsoft"
    assert medir._fuente(None) == "sin fuente"
