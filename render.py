#!/usr/bin/env python3
"""Render del vídeo dijkstra-vs-astar (1080×1920, 45 s, 30 fps).

Abre con las dos manchas de exploración creciendo a la vez y la pregunta
gancho; la carrera corre a igual ritmo de calles por segundo, así que A*
llega casi al instante mientras Dijkstra sigue expandiéndose. Después:
ruta óptima idéntica, fragmento de código, cociente medido y tarjeta
final. Música: tema Reox Lab CC0, variante por MD5 del slug módulo 3
(orden épica/ambiente/pulso) → «pulso» para este slug.

Uso en Magi: ``nice -n 10 python3 render.py``. Genera
dijkstra-vs-astar-9x16-v100.mp4 y dijkstra-vs-astar-portada.png.
"""

import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw

import estilo
from estilo import (ALTO, ANCHO, BLANCO, CARBON, DORADO, FPS, GRIS,
                    VINO_CLARO, cabecera, fmt_km, fmt_numero, fuente,
                    mapa_base, recuadro_de, tarjeta_codigo, tarjeta_final,
                    texto_centrado, Proyeccion)
from modelo import cifras, medir

SLUG = "dijkstra-vs-astar"
PANEL_X, PANEL_ANCHO, PANEL_ALTO = 48, 984, 545
PANEL_Y = (435, 1000)          # Dijkstra arriba, A* abajo
T_CARRERA = 16.0               # fin de la exploración
T_RUTA = 21.0                  # fin del plano de ruta idéntica
T_CODIGO = 27.0                # fin del fragmento de código
T_COCIENTE = 34.0              # fin del cociente grande
T_RESUMEN = 42.0               # fin del resumen; luego tarjeta final
CODIGO = [
    "# Dijkstra: prioridad = distancia recorrida",
    "prioridad = distancia[vecino]",
    "",
    "# A*: se suma la recta hasta la meta",
    "prioridad = distancia[vecino] + recta(vecino, meta)",
]


def ruta_musica():
    """Localiza el master WAV de la variante que toca a este slug.

    La variante se deriva del MD5 del slug módulo 3 (orden épica,
    ambiente, pulso), como manda la regla del tema musical.
    Devuelve: ruta al .wav normalizado en Magi o en el workspace.
    """
    variantes = ["epica", "ambiente", "pulso"]
    indice = int(hashlib.md5(SLUG.encode()).hexdigest(), 16) % 3
    nombre = f"reoxlab-tema-{variantes[indice]}-45s-norm.wav"
    for carpeta in (Path("/home/rixuko/musica-reoxlab"),
                    Path.home() / "workspace/reoxlab/musica"):
        if (carpeta / nombre).exists():
            print(f"música: {nombre}")
            return carpeta / nombre
    raise FileNotFoundError(nombre)


def lienzo_base(titulo_lineas):
    """Crea el lienzo con cabecera, título y marcos de panel.

    Parámetros: líneas del título principal.
    Devuelve: imagen RGB lista para pegar los paneles del mapa.
    """
    lienzo = Image.new("RGB", (ANCHO, ALTO), CARBON)
    cabecera(lienzo, "Simulado con Python · OpenStreetMap")
    dibujo = ImageDraw.Draw(lienzo)
    y = 282
    for linea in titulo_lineas:
        texto_centrado(dibujo, ANCHO // 2, y, linea,
                       fuente(54, "ExtraBold"), BLANCO)
        y += 68
    for py in PANEL_Y:
        dibujo.rounded_rectangle(
            [PANEL_X - 4, py - 4, PANEL_X + PANEL_ANCHO + 4,
             py + PANEL_ALTO + 4], radius=18, outline=(70, 70, 78), width=2)
    return lienzo


def etiqueta_panel(dibujo, py, nombre, calles, llegado):
    """Dibuja nombre del algoritmo y contador de calles sobre un panel.

    Parámetros: dibujo, y del panel, nombre, calles revisadas hasta ahora
    y si ya llegó a la meta. No devuelve nada.
    """
    dibujo.rounded_rectangle([PANEL_X + 18, py + 16, PANEL_X + 470, py + 92],
                             radius=16, fill=(16, 16, 20))
    dibujo.text((PANEL_X + 38, py + 28), nombre,
                font=fuente(42, "ExtraBold"), fill=DORADO)
    texto = f"{fmt_numero(calles)} calles revisadas"
    if llegado:
        texto += "  · ¡llegó!"
    f = fuente(36, "Bold")
    caja = dibujo.textbbox((0, 0), texto, font=f)
    ancho = caja[2] - caja[0]
    x1 = PANEL_X + PANEL_ANCHO - 18 - ancho - 36
    dibujo.rounded_rectangle([x1, py + PANEL_ALTO - 84,
                              PANEL_X + PANEL_ANCHO - 18,
                              py + PANEL_ALTO - 16], radius=16,
                             fill=(16, 16, 20))
    dibujo.text((x1 + 18 - caja[0], py + PANEL_ALTO - 72 - caja[1]),
                texto, font=f, fill=BLANCO)


def marcas(dibujo_panel, proyeccion, nodos, origen, destino):
    """Marca origen (Catedral) y destino (Estadio Morelos) en un panel.

    Parámetros: dibujo del panel, proyección, nodos y los dos ids.
    No devuelve nada; se dibuja sobre la capa del panel cada fotograma.
    """
    for nodo, etiqueta, color in ((origen, "Catedral", BLANCO),
                                  (destino, "Estadio Morelos", VINO_CLARO)):
        x, y = proyeccion.punto(*nodos[nodo])
        dibujo_panel.ellipse([x - 13, y - 13, x + 13, y + 13],
                             fill=color, outline=CARBON, width=3)
        f = fuente(30, "Bold")
        caja = dibujo_panel.textbbox((0, 0), etiqueta, font=f)
        tx = min(max(x + 20, 10), PANEL_ANCHO - (caja[2] - caja[0]) - 10)
        dibujo_panel.text((tx, y - 18), etiqueta, font=f, fill=BLANCO,
                          stroke_width=3, stroke_fill=CARBON)


def dibujar_ruta(capa, proyeccion, nodos, ruta):
    """Dibuja la ruta óptima en vino claro con núcleo blanco sobre la capa.

    Parámetros: capa del panel, proyección, nodos y lista de nodos.
    No devuelve nada.
    """
    puntos = [proyeccion.punto(*nodos[n]) for n in ruta]
    dibujo = ImageDraw.Draw(capa)
    dibujo.line(puntos, fill=VINO_CLARO, width=10, joint="curve")
    dibujo.line(puntos, fill=BLANCO, width=4, joint="curve")


def main():
    """Mide, anima los 1 350 fotogramas y codifica el MP4 con la música."""
    medicion = medir()
    datos = cifras(medicion)
    nodos, aristas = medicion["nodos"], medicion["aristas"]
    origen, destino = medicion["origen"], medicion["destino"]
    res = {"dijkstra": medicion["dijkstra"], "astar": medicion["astar"]}

    # Recuadro común: debe contener la mancha completa de Dijkstra.
    ids_vista = set(res["dijkstra"]["asentados"]) | {origen, destino}
    recuadro = recuadro_de(nodos, ids_vista, margen_frac=0.06)
    proyeccion = Proyeccion(*recuadro, PANEL_ANCHO, PANEL_ALTO, margen=30)
    base = mapa_base(nodos, aristas, proyeccion, PANEL_ANCHO, PANEL_ALTO)
    capas = {clave: base.copy() for clave in res}
    punteros = {clave: 0 for clave in res}
    ruta_dibujada = {clave: False for clave in res}
    max_calles = res["dijkstra"]["calles_revisadas"]

    lienzo_gancho = lienzo_base(
        ["¿Quién revisa menos calles", "para llegar al Estadio Morelos?"])
    lienzo_ruta = lienzo_base(
        ["Catedral → Estadio Morelos", "calles reales de Morelia"])
    lienzo_final = Image.new("RGB", (ANCHO, ALTO), CARBON)
    tarjeta_final(lienzo_final)

    salida = Path(__file__).resolve().parent / f"{SLUG}-9x16-v100.mp4"
    proceso = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{ANCHO}x{ALTO}", "-r", str(FPS), "-i", "-",
         "-i", str(ruta_musica()),
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-threads", "2", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-shortest", str(salida)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)

    total_fotogramas = int(estilo.DURACION_S * FPS)
    portada = None
    for fotograma in range(total_fotogramas):
        t = fotograma / FPS
        if t >= T_RESUMEN:
            proceso.stdin.write(lienzo_final.tobytes())
            continue
        # Avance de la carrera: igual ritmo de calles por segundo.
        objetivo = int(max_calles * min(t / T_CARRERA, 1.0))
        for clave in res:
            exploradas = res[clave]["exploradas"]
            meta = min(objetivo, len(exploradas))
            if meta > punteros[clave]:
                dibujo_capa = ImageDraw.Draw(capas[clave])
                for a, b in exploradas[punteros[clave]:meta]:
                    dibujo_capa.line(
                        [proyeccion.punto(*nodos[a]),
                         proyeccion.punto(*nodos[b])],
                        fill=DORADO, width=3)
                punteros[clave] = meta
            if (punteros[clave] >= len(exploradas)
                    and not ruta_dibujada[clave]):
                dibujar_ruta(capas[clave], proyeccion, nodos,
                             res[clave]["ruta"])
                ruta_dibujada[clave] = True

        lienzo = (lienzo_gancho if t < 3.0 else lienzo_ruta).copy()
        for i, clave in enumerate(("dijkstra", "astar")):
            panel = capas[clave].copy()
            marcas(ImageDraw.Draw(panel), proyeccion, nodos, origen, destino)
            lienzo.paste(panel, (PANEL_X, PANEL_Y[i]))
        dibujo = ImageDraw.Draw(lienzo)
        etiqueta_panel(dibujo, PANEL_Y[0], "Dijkstra",
                       punteros["dijkstra"],
                       punteros["dijkstra"] >= max_calles)
        etiqueta_panel(dibujo, PANEL_Y[1], "A*",
                       punteros["astar"],
                       punteros["astar"] >= res["astar"]["calles_revisadas"])

        # Franja inferior: una cifra por plano.
        if t < T_CARRERA:
            texto_centrado(dibujo, ANCHO // 2, 1660,
                           "Dijkstra explora en todas direcciones",
                           fuente(40, "SemiBold"), GRIS)
            texto_centrado(dibujo, ANCHO // 2, 1720,
                           "A* apunta a la meta",
                           fuente(40, "SemiBold"), GRIS)
        elif t < T_RUTA:
            texto_centrado(dibujo, ANCHO // 2, 1640, "Misma ruta óptima",
                           fuente(48, "Bold"), BLANCO)
            texto_centrado(dibujo, ANCHO // 2, 1710,
                           f"{fmt_km(datos['ruta_km'])} km",
                           fuente(96, "ExtraBold"), DORADO)
        elif t < T_CODIGO:
            tarjeta_codigo(lienzo, CODIGO, "La única diferencia: la heurística")
        elif t < T_COCIENTE:
            texto_centrado(dibujo, ANCHO // 2, 1630,
                           f"A* revisó {fmt_km(datos['cociente_calles'], 1)}×",
                           fuente(88, "ExtraBold"), DORADO)
            texto_centrado(dibujo, ANCHO // 2, 1740, "menos calles",
                           fuente(56, "Bold"), BLANCO)
        else:
            texto_centrado(
                dibujo, ANCHO // 2, 1630,
                f"{fmt_numero(datos['calles_dijkstra'])} contra "
                f"{fmt_numero(datos['calles_astar'])} calles",
                fuente(52, "Bold"), BLANCO)
            texto_centrado(dibujo, ANCHO // 2, 1710,
                           "Calles reales de Morelia · OpenStreetMap",
                           fuente(38, "SemiBold"), GRIS)
            texto_centrado(dibujo, ANCHO // 2, 1766,
                           "Simulado con Python · código en el repo",
                           fuente(38, "SemiBold"), GRIS)
        if portada is None and t >= 18.0:
            portada = lienzo.copy()
        proceso.stdin.write(lienzo.tobytes())

    proceso.stdin.close()
    proceso.wait()
    if portada is not None:
        portada.save(Path(__file__).resolve().parent
                     / f"{SLUG}-portada.png")
    print(f"vídeo: {salida} ({salida.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
