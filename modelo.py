#!/usr/bin/env python3
"""Dijkstra contra A* en las calles reales de Morelia (Reox Lab).

Mismo origen y destino para ambos: Catedral de Morelia → Estadio Morelos,
sobre el grafo vial de OpenStreetMap compartido de la serie Algoritmos en
Morelia (``../datos/morelia.json.gz``, generado por
``../descargar_grafo.py``). Dijkstra explora en todas direcciones; A* suma
a la prioridad la distancia en línea recta a la meta. Ambos deben dar la
misma ruta óptima; la cifra del vídeo es cuántas calles revisa cada uno.

Al ejecutarse imprime las cifras medidas y las guarda en cifras.json.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grafo import adyacencia, astar, cargar_grafo, dijkstra, nodo_mas_cercano

# Lugares reconocibles de Morelia (coordenadas aproximadas; se usa el nodo
# vial más cercano de cada una).
CATEDRAL = (19.7026, -101.1949)
ESTADIO_MORELOS = (19.7328, -101.1819)


def medir():
    """Corre Dijkstra y A* entre Catedral y Estadio Morelos y mide todo.

    Devuelve: dict con nodos, aristas, origen, destino, resultados de cada
    algoritmo (ruta, distancia, orden de exploración) y tiempos en ms.
    """
    nodos, aristas = cargar_grafo()
    ady = adyacencia(nodos, aristas, dirigida=True)
    origen, d_origen = nodo_mas_cercano(nodos, *CATEDRAL)
    destino, d_destino = nodo_mas_cercano(nodos, *ESTADIO_MORELOS)

    t0 = time.perf_counter()
    res_dijkstra = dijkstra(ady, origen, destino)
    ms_dijkstra = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    res_astar = astar(ady, nodos, origen, destino)
    ms_astar = (time.perf_counter() - t0) * 1000

    return {
        "nodos": nodos, "aristas": aristas,
        "origen": origen, "destino": destino,
        "dist_nodo_origen_m": d_origen, "dist_nodo_destino_m": d_destino,
        "dijkstra": res_dijkstra, "astar": res_astar,
        "ms_dijkstra": ms_dijkstra, "ms_astar": ms_astar,
    }


def cifras(medicion):
    """Extrae las cifras publicables de una medición.

    Parámetros: el dict de ``medir``.
    Devuelve: dict JSON-serializable con ruta km, calles y nodos explorados
    por algoritmo, cociente y tiempos.
    """
    d, a = medicion["dijkstra"], medicion["astar"]
    return {
        "origen": "Catedral de Morelia",
        "destino": "Estadio Morelos",
        "ruta_km": d["distancia_m"] / 1000.0,
        "ruta_km_astar": a["distancia_m"] / 1000.0,
        "calles_dijkstra": d["calles_revisadas"],
        "calles_astar": a["calles_revisadas"],
        "nodos_dijkstra": len(d["asentados"]),
        "nodos_astar": len(a["asentados"]),
        "cociente_calles": d["calles_revisadas"] / a["calles_revisadas"],
        "ms_dijkstra": medicion["ms_dijkstra"],
        "ms_astar": medicion["ms_astar"],
        "nodos_grafo": len(medicion["nodos"]),
        "aristas_grafo": len(medicion["aristas"]),
    }


def main():
    """Mide, guarda cifras.json junto a este archivo e imprime el resumen."""
    datos = cifras(medir())
    ruta = Path(__file__).resolve().parent / "cifras.json"
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False))
    print(f"ruta óptima: {datos['ruta_km']:.3f} km "
          f"(A*: {datos['ruta_km_astar']:.3f} km)")
    print(f"calles revisadas Dijkstra: {datos['calles_dijkstra']}")
    print(f"calles revisadas A*:       {datos['calles_astar']}")
    print(f"cociente: {datos['cociente_calles']:.2f}x")
    print(f"nodos explorados: {datos['nodos_dijkstra']} vs "
          f"{datos['nodos_astar']}")
    print(f"tiempo: {datos['ms_dijkstra']:.1f} ms vs "
          f"{datos['ms_astar']:.1f} ms")


if __name__ == "__main__":
    main()
