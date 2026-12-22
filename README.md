# Dijkstra contra A* en Morelia — Reox Lab

Episodio 01/14 de la serie **Algoritmos en Morelia**: Dijkstra y A*
buscan la ruta más corta de la Catedral de Morelia al Estadio Morelos
sobre las calles reales de la ciudad.

- **Dijkstra** siempre sigue por lo más barato hasta ahora; como no sabe
  dónde está la meta, explora en todas direcciones.
- **A\*** suma a la prioridad la distancia en línea recta a la meta:
  estima lo que falta y apunta al destino.

Ambos encuentran la misma ruta óptima, pero A* revisa muchas menos
calles. Esa es la idea detrás de las apps de mapas y el GPS.

## Cifras medidas

Sobre el grafo vial real de Morelia (64 115 nodos y 77 782 tramos):

- Ruta óptima (ambos, verificado por test): **4,32 km**
- Calles revisadas: Dijkstra **23 560** contra A* **1 668**
- Cociente: **14,1× menos calles** con A*
- Nodos asentados: 10 618 contra 817
- En línea recta, Catedral → Estadio Morelos: 3,55 km

## Cómo correr

```sh
python3 modelo.py       # mide e imprime las cifras (cifras.json)
python3 test_modelo.py  # tests de optimalidad idéntica
python3 render_v2.py --rapido   # fotogramas, mosaico y portada
python3 render_v2.py            # vídeo 1080×1920, 60 s (ffmpeg + PIL)
python3 render_v2.py --musica pista.wav  # vídeo final a -14 LUFS
```

El grafo vial (`datos/morelia.json.gz`) se descargó de OpenStreetMap con
`descargar_grafo.py` (Overpass API) y se reutiliza en toda la serie. La
exploración del vídeo se anima con el orden real de visita de cada
algoritmo; la tarjeta de cierre es el activo oficial de la marca
(`tarjeta-suscripcion-oficial.png`), compuesto tal cual.

## Datos y licencias

Calles © colaboradores de OpenStreetMap, licencia ODbL.
Código y vídeo: Reox Lab. Simulado con Python / NumPy.
