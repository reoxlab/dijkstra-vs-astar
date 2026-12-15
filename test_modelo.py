"""Tests de dijkstra-vs-astar: optimalidad idéntica y cifras coherentes.

Se corren con ``python3 -m pytest test_modelo.py`` o directamente con
``python3 test_modelo.py`` (sin pytest) desde esta carpeta.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import medir

_MEDICION = None


def medicion():
    """Devuelve la medición compartida, calculándola una sola vez."""
    global _MEDICION
    if _MEDICION is None:
        _MEDICION = medir()
    return _MEDICION


def test_misma_ruta_optima():
    """Dijkstra y A* encuentran rutas de exactamente la misma longitud."""
    m = medicion()
    d, a = m["dijkstra"]["distancia_m"], m["astar"]["distancia_m"]
    assert d is not None and a is not None
    assert abs(d - a) < 1e-6, f"Dijkstra {d} m vs A* {a} m"


def test_ruta_continua_y_valida():
    """Cada ruta va del origen al destino por calles reales del grafo."""
    m = medicion()
    aristas_validas = set()
    for a, b, _, unico in m["aristas"]:
        aristas_validas.add((a, b))
        if not unico:
            aristas_validas.add((b, a))
    for clave in ("dijkstra", "astar"):
        ruta = m[clave]["ruta"]
        assert ruta[0] == m["origen"] and ruta[-1] == m["destino"]
        for a, b in zip(ruta, ruta[1:]):
            assert (a, b) in aristas_validas, f"tramo inexistente {a}->{b}"


def test_astar_revisa_menos_calles():
    """A* revisa menos calles y asienta menos nodos que Dijkstra."""
    m = medicion()
    assert (m["astar"]["calles_revisadas"]
            < m["dijkstra"]["calles_revisadas"])
    assert len(m["astar"]["asentados"]) < len(m["dijkstra"]["asentados"])


def test_calles_revisadas_coherentes():
    """El contador de calles coincide con las aristas exploradas registradas."""
    m = medicion()
    for clave in ("dijkstra", "astar"):
        assert (m[clave]["calles_revisadas"]
                == len(m[clave]["exploradas"]))


if __name__ == "__main__":
    for nombre, funcion in sorted(globals().items()):
        if nombre.startswith("test_"):
            funcion()
            print(f"OK {nombre}")
    print("todos los tests en verde")
