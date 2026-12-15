# SPEC — dijkstra-vs-astar (vídeo corto Reox Lab)

- **Publicación:** sábado 6 de febrero de 2027, 19:00 CST, 5 redes
  (Facebook en la Página «Reox Lab», Instagram, Threads, YouTube, X) +
  TikTok en tanda posterior. FB/YT se programan sáb 9 ene 2027 19:00;
  X sáb 9 ene 19:15. Primer sábado de la cadencia 6/semana.
- **Fuentes internas:** reel de codinggopher, 2026-12-14
  (https://www.instagram.com/reel/Dg9MqXUNCbF/, Dijkstra vs A* en Nueva
  Delhi) y reel de Dijkstra sobre Ciudad Ho Chi Minh compartido el
  2026-12-03. Sin leyenda de crédito en vídeo ni textos.
- **Aprobado por Francisco:** 2026-12-14 23:31.

## Concepto

Dijkstra contra A* sobre las calles reales de Morelia: mismo origen y
mismo destino, Dijkstra explora en todas direcciones y A* apunta a la
meta con una heurística; ambos encuentran la misma ruta óptima, pero A*
revisa muchas menos calles. La cifra del vídeo es ese cociente, medido.

## Simulación (Python en Magi)

- Grafo vial real de Morelia desde OpenStreetMap (descarga única con
  osmnx o extracción Overpass; datos ODbL, atribución en README y en el
  pie de publicación si aplica). Nodos = intersecciones, aristas =
  calles con longitud en metros.
- Origen y destino reconocibles de Morelia, distancia de ruta de varios
  km, elegidos para que la diferencia de exploración se vea.
- Dijkstra y A* (heurística euclidiana admisible) sobre el mismo grafo,
  registrando el orden de visita para animar la mancha de exploración.
- Cifras medidas, nunca copiadas del reel: calles/nodos explorados por
  cada algoritmo, cociente entre ambos, longitud de la ruta óptima en km
  idéntica para los dos (verificado por test), tiempo de cómputo.
- Mapa en tonos de la marca sobre carbón; exploración en dorado, ruta
  final en vino o blanco según legibilidad; contadores en español
  («calles revisadas», «ruta: X,XX km»).

## Formato (esqueleto maestro §2.3)

- 45,0 s, 1080×1920, 30 fps, español, km y m.
- Logo v2 circuito dorado en cabecera; pastilla «Simulado con Python».
- Tema musical propio CC0, variante derivada del slug (hash módulo 3).
- Gancho 0–3 s: las dos manchas creciendo a la vez + pregunta breve.
  Cero código en la apertura.
- Fragmento de código fijo de 1–6 líneas a mitad del vídeo (la diferencia
  Dijkstra/A*: la heurística en la prioridad), letra grande; archivo
  completo en el repo.
- Una cifra por plano; tarjeta de suscripción solo al final.
- Toda función comentada en español.

## Repos y verificación

- Gitea privado fpena/dijkstra-vs-astar + GitHub público
  reoxlab/dijkstra-vs-astar, rama dev; crear cuando llegue su turno, cada
  repo con su sí tras su aviso.
- Verificación completa: tests en verde (incluido: ambas rutas óptimas
  con igual longitud), HEAD = origin/dev, 45,0 s, 1080×1920, audio real,
  fotogramas leídos, cifras en pantalla idénticas a las medidas.
- Crons solo tras verificar y con textos aprobados por Francisco; el cron
  de Facebook ordena actuar como la Página «Reox Lab».
