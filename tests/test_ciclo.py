import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ciclo import NIVELES, aplicar, decidir, estado_nuevo


def test_compra_todos_los_tramos_cruzados():
    est = estado_nuevo(1000)
    orden = decidir(est, dd=-0.62, precio=47000)
    assert orden == ("buy", [0, 1, 2, 3])
    assert aplicar(est, orden, 47000) == 4
    assert est["efectivo"] == 0 and est["qty"] > 0


def test_no_compra_sin_caida():
    assert decidir(estado_nuevo(1000), dd=-0.10, precio=100000) is None


def test_cada_nivel_se_usa_una_sola_vez():
    est = estado_nuevo(1000)
    aplicar(est, decidir(est, -0.35, 80000), 80000)
    assert est["usados"] == [0]
    assert decidir(est, -0.35, 80000) is None


def test_no_vende_sin_ganancia_minima():
    est = estado_nuevo(1000)
    aplicar(est, ("buy", [0, 1, 2, 3]), 50000)
    # cae 30% desde el pico pero la posición no tiene +50%: NO vende
    assert decidir(est, dd=-0.65, precio=35000) is None


def test_vende_con_ganancia_y_trailing():
    est = estado_nuevo(1000)
    aplicar(est, ("buy", [0, 1, 2, 3]), 50000)
    assert decidir(est, dd=-0.20, precio=120000) is None       # nuevo pico
    orden = decidir(est, dd=-0.45, precio=83000)                # -31% del pico, +66% sobre coste
    assert orden == ("sell", 1.0)
    aplicar(est, orden, 83000)
    assert est["qty"] == 0 and est["usados"] == []              # niveles re-armados
    assert est["efectivo"] > 1000                                # ganó pese a comisiones


def test_comision_se_descuenta():
    est = estado_nuevo(1000)
    aplicar(est, ("buy", [0, 1, 2, 3]), 50000)
    assert est["qty"] < 1000 / 50000
