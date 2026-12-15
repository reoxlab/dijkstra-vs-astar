# Dijkstra contra A* en Morelia — Reox Lab

Vídeo corto de la serie **Algoritmos en Morelia**: Dijkstra y A* buscan la
ruta de la Catedral de Morelia al Estadio Morelos sobre las calles reales
de la ciudad. Dijkstra explora en todas direcciones; A* suma a la
prioridad la distancia en línea recta a la meta. Ambos encuentran la
misma ruta óptima, pero A* revisa muchas menos calles.

## Cifras medidas

- Ruta óptima (ambos, verificado por test): **4,32 km**
- Calles revisadas: Dijkstra **23 560** contra A* **1 668**
- Cociente: **14,1× menos calles** con A*
- Nodos explorados: 10 618 contra 817

## Cómo correr

```sh
python3 modelo.py       # mide e imprime las cifras (cifras.json)
python3 test_modelo.py  # tests de optimalidad idéntica
python3 render.py       # vídeo 1080×1920, 45 s (necesita ffmpeg y PIL)
```

El grafo vial (`datos/morelia.json.gz`, 64 115 nodos y 77 782 tramos) se
descargó de OpenStreetMap con `descargar_grafo.py` (Overpass API) y se
reutiliza en toda la serie. La música es el tema propio de Reox Lab
(CC0 1.0), variante «pulso» derivada del slug.

## Datos y licencias

Calles © colaboradores de OpenStreetMap, licencia ODbL.
Código y vídeo: Reox Lab. Simulado con Python.
