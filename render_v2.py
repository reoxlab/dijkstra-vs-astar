#!/usr/bin/env python3
"""Render v2.0.0 de dijkstra-vs-astar — «Algoritmos en Morelia» 01/14.

Vídeo vertical 1080×1920, 30 fps, 60,0 s. Explica en orden el problema
real (Catedral → Estadio Morelos por la ruta más corta), qué hace cada
algoritmo en palabras llanas, la prueba medida sobre el grafo real de
calles de Morelia (OpenStreetMap), para qué sirve y el veredicto.
La exploración se anima con el orden real de visita del modelo
(``modelo.medir``): nada del frente de búsqueda es decorativo.

Uso:
    python3 render_v2.py --rapido          # fotogramas + mosaico + portada
    python3 render_v2.py                   # vídeo sin música + eventos
    python3 render_v2.py --musica pista.wav  # vídeo final a -14 LUFS

La tarjeta de cierre es el activo canónico de la marca
(``tarjeta-suscripcion-oficial.png`` junto a este archivo o en ``ref/``),
compuesto exacto en los últimos 2,8 s, sin redibujarlo.
"""

import argparse
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estilo import cargar_logo, fmt_km, fmt_numero, fuente, fuente_mono
from grafo import adyacencia
from modelo import medir

ANCHO, ALTO = 1080, 1920
FPS = 30
DURACION_S = 60.0
AQUI = Path(__file__).resolve().parent

# Paleta fija de la serie «Algoritmos en Morelia».
FONDO = (11, 34, 57)          # #0B2239 mapa nocturno azul petróleo
CARBON = (19, 19, 21)         # #131315
PANEL = (13, 27, 43)
PANEL_CLARO = (18, 38, 59)
CALLE = (214, 205, 182)       # crema tenue (se dibuja con alfa bajo)
CREMA = (245, 242, 235)
GRIS = (176, 190, 205)
CIAN = (53, 208, 230)         # #35D0E6 algoritmo A: Dijkstra
CORAL = (255, 122, 89)        # #FF7A59 algoritmo B: A*
DORADO = (204, 167, 87)       # #CCA757 resultado óptimo
VINO = (128, 0, 30)           # #80001E solo cabecera/leyenda
DESCARTADO = (110, 128, 148)

MARGEN = 44
MAPA = (MARGEN, 316, ANCHO - MARGEN, 1500)      # panel protagonista
INFERIOR = (MARGEN, 1524, ANCHO - MARGEN, 1876)  # contadores / texto


def suavizar(u):
    """Easing suave (smoothstep) para cámara, contadores y fundidos.

    Parámetros: u en [0, 1]. Devuelve: valor suavizado en [0, 1].
    """
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def interpolar(a, b, u):
    """Interpola linealmente entre a y b con factor u en [0, 1]."""
    return a + (b - a) * u


def mezclar(c1, c2, u):
    """Mezcla dos colores RGB con factor u en [0, 1]; devuelve tupla RGB."""
    return tuple(round(interpolar(a, b, u)) for a, b in zip(c1, c2))


def ancho_texto(dibujo, texto, fnt):
    """Ancho en píxeles de un texto con la fuente dada."""
    caja = dibujo.textbbox((0, 0), texto, font=fnt)
    return caja[2] - caja[0]


def texto_en(dibujo, x, y, texto, fnt, color, ancla="la"):
    """Dibuja texto con ancla PIL («la» izquierda, «ma» centro, «ra» derecha).

    Parámetros: dibujo, posición, texto, fuente, color y ancla horizontal
    (la vertical siempre es el borde superior). No devuelve nada.
    """
    dibujo.text((x, y), texto, font=fnt, fill=color, anchor=ancla)


def pastilla(dibujo, x, y, texto, fnt, borde, fondo=(8, 18, 30), texto_color=CREMA,
             ancla="la", relleno_x=20, alto=None):
    """Dibuja una etiqueta en pastilla oscura con borde de color.

    Parámetros: dibujo, posición (según ancla horizontal), texto, fuente,
    color del borde y opcionales. Devuelve: caja (x0, y0, x1, y1) dibujada.
    """
    ancho = ancho_texto(dibujo, texto, fnt) + 2 * relleno_x
    alto = alto or (fnt.size + 26)
    if ancla == "ma":
        x0 = x - ancho / 2
    elif ancla == "ra":
        x0 = x - ancho
    else:
        x0 = x
    caja = [x0, y, x0 + ancho, y + alto]
    dibujo.rounded_rectangle(caja, radius=alto / 2, fill=fondo, outline=borde, width=3)
    dibujo.text((x0 + ancho / 2, y + alto / 2), texto, font=fnt,
                fill=texto_color, anchor="mm")
    return tuple(caja)


class Mundo:
    """Mapa base pre-renderizado a alta resolución y capas de exploración.

    Proyecta lat/lon a píxeles de un lienzo «mundo» que cubre toda la zona
    explorada por Dijkstra más el destino; la cámara recorta y escala ese
    lienzo por fotograma, así no se redibujan las 77 782 calles cada vez.
    """

    def __init__(self, medicion):
        """Construye el mapa base y precalcula segmentos en píxeles mundo.

        Parámetros: dict de ``modelo.medir``. No devuelve nada.
        """
        self.m = medicion
        nodos = medicion["nodos"]
        # Encuadre mundo: extensión de Dijkstra + destino, con margen.
        ids = medicion["dijkstra"]["asentados"] + [medicion["destino"]]
        lats = [nodos[i][0] for i in ids]
        lons = [nodos[i][1] for i in ids]
        self.lat0 = (min(lats) + max(lats)) / 2
        self.lon0 = (min(lons) + max(lons)) / 2
        self.cos_lat = math.cos(math.radians(self.lat0))
        self.escala = 0.30  # píxeles mundo por metro
        ancho_m = (max(lons) - min(lons)) * 111_320 * self.cos_lat
        alto_m = (max(lats) - min(lats)) * 110_540
        self.ancho = int(ancho_m * self.escala) + 1000
        self.alto = int(alto_m * self.escala) + 1000
        self.base = self._mapa_base()
        self.origen_px = self.px(nodos[medicion["origen"]])
        self.destino_px = self.px(nodos[medicion["destino"]])
        self.segmentos = {}
        for clave in ("dijkstra", "astar"):
            self.segmentos[clave] = [
                (self.px(nodos[a]), self.px(nodos[b]))
                for a, b in medicion[clave]["exploradas"]
            ]
        self.ruta_px = [self.px(nodos[i]) for i in medicion["dijkstra"]["ruta"]]
        self._capas = {}

    def px(self, latlon):
        """Convierte (lat, lon) en píxeles del lienzo mundo.

        Parámetros: tupla (latitud, longitud) en grados.
        Devuelve: tupla (x, y) en píxeles mundo (y crece hacia el sur).
        """
        lat, lon = latlon
        x = (lon - self.lon0) * 111_320 * self.cos_lat * self.escala + self.ancho / 2
        y = (self.lat0 - lat) * 110_540 * self.escala + self.alto / 2
        return (x, y)

    def _mapa_base(self):
        """Dibuja las calles reales en crema tenue sobre azul petróleo.

        Devuelve: imagen RGB del lienzo mundo con viñeta suave.
        """
        img = Image.new("RGB", (self.ancho, self.alto), FONDO)
        # Degradado vertical sutil + viñeta para dar profundidad nocturna.
        yy = np.linspace(0, 1, self.alto)[:, None]
        xx = np.linspace(0, 1, self.ancho)[None, :]
        base = np.array(FONDO, dtype=np.float32)
        factor = 1.10 - 0.28 * yy - 0.35 * ((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
        fondo = np.clip(base[None, None, :] * factor[:, :, None], 0, 255)
        img = Image.fromarray(fondo.astype(np.uint8), "RGB")
        capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        nodos = self.m["nodos"]
        for a, b, _longitud, _unico in self.m["aristas"]:
            dibujo.line([self.px(nodos[a]), self.px(nodos[b])],
                        fill=CALLE + (72,), width=1)
        img.paste(Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB"), (0, 0))
        return img

    def capa_exploracion(self, clave, hasta, color):
        """Capa RGBA con las primeras ``hasta`` calles exploradas de un algoritmo.

        Parámetros: clave («dijkstra»/«astar»), número de calles y color.
        Devuelve: imagen RGBA del tamaño mundo. Es incremental: reutiliza
        la capa anterior y solo añade los segmentos nuevos.
        """
        guardada = self._capas.get(clave)
        if guardada is None or guardada[0] > hasta:
            capa = Image.new("RGBA", (self.ancho, self.alto), (0, 0, 0, 0))
            desde = 0
        else:
            capa, desde = guardada[1], guardada[0]
        if hasta > desde:
            dibujo = ImageDraw.Draw(capa)
            for p1, p2 in self.segmentos[clave][desde:hasta]:
                dibujo.line([p1, p2], fill=color + (185,), width=3)
            self._capas[clave] = (hasta, capa)
        return capa

    def frente(self, clave, hasta, color, ultimas=420):
        """Capa con el borde vivo del frente: últimas calles, más brillantes.

        Parámetros: clave, calles exploradas hasta ahora, color y cuántas
        calles recientes forman el frente. Devuelve: imagen RGBA mundo.
        """
        capa = Image.new("RGBA", (self.ancho, self.alto), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        desde = max(0, hasta - ultimas)
        brillante = mezclar(color, (255, 255, 255), 0.45)
        for p1, p2 in self.segmentos[clave][desde:hasta]:
            dibujo.line([p1, p2], fill=brillante + (235,), width=3)
        return capa

    def capa_ruta(self, fraccion=1.0, pulso=None):
        """Capa con la ruta óptima dorada (parcial si fraccion < 1).

        Parámetros: fracción de la ruta dibujada y posición opcional del
        pulso luminoso (fracción 0–1) que la recorre. Devuelve: RGBA mundo.
        """
        capa = Image.new("RGBA", (self.ancho, self.alto), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        puntos = self._ruta_parcial(fraccion)
        if len(puntos) >= 2:
            dibujo.line(puntos, fill=DORADO + (90,), width=11, joint="curve")
            dibujo.line(puntos, fill=DORADO + (255,), width=5, joint="curve")
            dibujo.line(puntos, fill=(255, 240, 200, 255), width=2, joint="curve")
        if pulso is not None:
            x, y = self._punto_en_ruta(pulso)
            for radio, alfa in ((40, 60), (24, 130), (11, 255)):
                dibujo.ellipse([x - radio, y - radio, x + radio, y + radio],
                               fill=(255, 226, 150, alfa))
        return capa

    def _longitudes_ruta(self):
        """Longitudes acumuladas (px mundo) de cada vértice de la ruta."""
        if not hasattr(self, "_acum_ruta"):
            acum = [0.0]
            for p1, p2 in zip(self.ruta_px, self.ruta_px[1:]):
                acum.append(acum[-1] + math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
            self._acum_ruta = acum
        return self._acum_ruta

    def _ruta_parcial(self, fraccion):
        """Puntos de la ruta hasta la fracción pedida de su longitud."""
        acum = self._longitudes_ruta()
        objetivo = acum[-1] * min(1.0, max(0.0, fraccion))
        puntos = [self.ruta_px[0]]
        for i in range(1, len(self.ruta_px)):
            if acum[i] <= objetivo:
                puntos.append(self.ruta_px[i])
            else:
                tramo = acum[i] - acum[i - 1] or 1.0
                u = (objetivo - acum[i - 1]) / tramo
                p1, p2 = self.ruta_px[i - 1], self.ruta_px[i]
                puntos.append((interpolar(p1[0], p2[0], u),
                               interpolar(p1[1], p2[1], u)))
                break
        return puntos

    def _punto_en_ruta(self, fraccion):
        """Punto (x, y) mundo situado a la fracción dada de la ruta."""
        return self._ruta_parcial(fraccion)[-1]

    def vista(self, centro, ancho_vista, capas, destino_ancho, destino_alto):
        """Recorta el mundo con la cámara pedida y compone las capas.

        Parámetros: centro (x, y) mundo, ancho visible en px mundo, lista
        de capas RGBA mundo y tamaño destino. Devuelve: imagen RGB destino.
        La altura visible se deriva del aspecto destino (misma escala x/y).
        """
        alto_vista = ancho_vista * destino_alto / destino_ancho
        caja = (centro[0] - ancho_vista / 2, centro[1] - alto_vista / 2,
                centro[0] + ancho_vista / 2, centro[1] + alto_vista / 2)
        img = Image.new("RGBA", (round(ancho_vista), round(alto_vista)),
                        FONDO + (255,))
        # Recorte con relleno FONDO fuera del mundo (sin bandas negras):
        # se pega solo la intersección de la caja con el lienzo mundo.
        x0, y0 = round(caja[0]), round(caja[1])
        recorte = (max(0, x0), max(0, y0),
                   min(self.ancho, round(caja[2])), min(self.alto, round(caja[3])))
        destino = (recorte[0] - x0, recorte[1] - y0)
        img.alpha_composite(self.base.crop(recorte).convert("RGBA"), destino)
        for capa in capas:
            img.alpha_composite(capa.crop(recorte), destino)
        return img.convert("RGB").resize((destino_ancho, destino_alto),
                                          Image.LANCZOS)

    def a_panel(self, punto, centro, ancho_vista, panel):
        """Convierte un punto mundo a coordenadas del panel en pantalla.

        Parámetros: punto mundo, cámara (centro y ancho visible) y caja del
        panel (x0, y0, x1, y1). Devuelve: (x, y) en píxeles de pantalla.
        """
        ancho_panel = panel[2] - panel[0]
        alto_panel = panel[3] - panel[1]
        alto_vista = ancho_vista * alto_panel / ancho_panel
        x = panel[0] + (punto[0] - (centro[0] - ancho_vista / 2)) / ancho_vista * ancho_panel
        y = panel[1] + (punto[1] - (centro[1] - alto_vista / 2)) / alto_vista * alto_panel
        return (x, y)

    def metros_por_pixel_panel(self, ancho_vista, panel):
        """Metros reales que representa un píxel del panel con esta cámara."""
        return (ancho_vista / self.escala) / (panel[2] - panel[0])


# ---------------------------------------------------------------- escena

_LOGO = None
_TARJETA = None


def logo():
    """Logo v2 dorado de cabecera (cacheado), alto 118 px."""
    global _LOGO
    if _LOGO is None:
        _LOGO = cargar_logo(118)
    return _LOGO


def tarjeta_oficial():
    """Tarjeta canónica de suscripción, exacta, 1080×1920 (cacheada).

    La busca junto al script o en ``ref/``. Devuelve: imagen RGB.
    """
    global _TARJETA
    if _TARJETA is None:
        for candidata in (AQUI / "tarjeta-suscripcion-oficial.png",
                          AQUI / "ref" / "tarjeta-suscripcion-oficial.png"):
            if candidata.exists():
                _TARJETA = Image.open(candidata).convert("RGB")
                break
        else:
            raise FileNotFoundError("tarjeta-suscripcion-oficial.png no encontrada")
    return _TARJETA


def cabecera_serie(lienzo):
    """Cabecera fija: logo v2, serie 01/14 y pastilla de herramientas.

    Parámetros: lienzo RGB. Modifica en sitio; el vino solo aparece como
    filete bajo la cabecera.
    """
    img_logo = logo()
    lienzo.paste(img_logo, (MARGEN, 24), img_logo)
    dibujo = ImageDraw.Draw(lienzo)
    x = MARGEN + img_logo.width + 24
    texto_en(dibujo, x, 30, "REOX LAB", fuente(46, "ExtraBold"), DORADO)
    texto_en(dibujo, x + 2, 92, "ALGORITMOS EN MORELIA · 01/14",
             fuente(29, "SemiBold"), CREMA)
    pastilla(dibujo, ANCHO - MARGEN, 34, "Simulado con Python / NumPy",
             fuente(27, "SemiBold"), DORADO, ancla="ra", relleno_x=18)
    dibujo.rectangle([0, 164, ANCHO, 168], fill=VINO)


def titulo(lienzo, linea1, linea2, color2, avance=1.0):
    """Título de acto en dos líneas bajo la cabecera, con entrada suave.

    Parámetros: lienzo, textos, color de la segunda línea y avance de la
    animación de entrada (0–1). Modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    dy = round((1 - suavizar(avance)) * 10)
    texto_en(dibujo, MARGEN, 180 + dy, linea1, fuente(53, "ExtraBold"), CREMA)
    texto_en(dibujo, MARGEN, 244 + dy, linea2, fuente(53, "ExtraBold"), color2)


def pegar_panel(lienzo, imagen, panel, borde=(58, 84, 112)):
    """Pega una imagen en un panel con esquinas redondeadas y borde.

    Parámetros: lienzo, imagen ya al tamaño del panel, caja del panel y
    color del borde. Modifica en sitio.
    """
    ancho, alto = panel[2] - panel[0], panel[3] - panel[1]
    mascara = Image.new("L", (ancho, alto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, ancho - 1, alto - 1],
                                              radius=26, fill=255)
    lienzo.paste(imagen, (panel[0], panel[1]), mascara)
    ImageDraw.Draw(lienzo).rounded_rectangle(
        [panel[0], panel[1], panel[2] - 1, panel[3] - 1],
        radius=26, outline=borde, width=3)


def pin(dibujo, x, y, color, escala=1.0):
    """Pin de lugar: anillo crema, núcleo de color y tallo hacia el punto.

    Parámetros: dibujo, punto exacto (x, y), color y escala. Modifica en sitio.
    """
    r = 17 * escala
    cy = y - 44 * escala
    dibujo.line([x, y, x, cy + r * 0.6], fill=CREMA, width=max(2, round(4 * escala)))
    dibujo.ellipse([x - r, cy - r, x + r, cy + r], fill=color, outline=CREMA,
                   width=max(2, round(4 * escala)))
    dibujo.ellipse([x - r * 0.38, cy - r * 0.38, x + r * 0.38, cy + r * 0.38],
                   fill=CREMA)
    dibujo.ellipse([x - 5, y - 5, x + 5, y + 5], fill=CREMA)


def etiqueta_lugar(dibujo, punto, texto, color, desplazamiento, panel):
    """Pastilla de lugar con línea guía hasta su punto, dentro del panel.

    Parámetros: dibujo, punto en pantalla, texto, color de borde,
    desplazamiento (dx, dy) de la pastilla respecto al punto y panel.
    La pastilla se recorta para no salir del panel. Modifica en sitio.
    """
    fnt = fuente(31, "Bold")
    ancho = ancho_texto(dibujo, texto, fnt) + 40
    alto = 58
    x0 = min(max(punto[0] + desplazamiento[0], panel[0] + 14),
             panel[2] - 14 - ancho)
    y0 = min(max(punto[1] + desplazamiento[1], panel[1] + 14),
             panel[3] - 14 - alto)
    centro = (x0 + ancho / 2, y0 + alto / 2)
    dibujo.line([punto, centro], fill=color, width=3)
    dibujo.ellipse([punto[0] - 6, punto[1] - 6, punto[0] + 6, punto[1] + 6],
                   fill=color, outline=CREMA, width=2)
    pastilla(dibujo, x0, y0, texto, fnt, color, alto=alto)


def adornos_mapa(lienzo, mundo, centro, ancho_vista, panel, leyenda):
    """Escala «1 km», flecha de norte y leyenda de colores dentro del mapa.

    Parámetros: lienzo, mundo, cámara, panel y lista de (texto, color) de
    leyenda. Modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    # Barra de escala: píxeles de panel que representan 1 km real.
    mpp = mundo.metros_por_pixel_panel(ancho_vista, panel)
    px_km = 1000 / mpp
    x0, y0 = panel[0] + 30, panel[3] - 44
    dibujo.rectangle([x0 - 12, y0 - 34, x0 + px_km + 12, y0 + 16],
                     fill=(8, 18, 30))
    dibujo.rectangle([x0, y0, x0 + px_km / 2, y0 + 8], fill=CREMA)
    dibujo.rectangle([x0 + px_km / 2, y0, x0 + px_km, y0 + 8], fill=DORADO)
    texto_en(dibujo, x0 + px_km / 2, y0 - 32, "1 km", fuente(26, "SemiBold"),
             CREMA, ancla="ma")
    # Norte.
    nx, ny = panel[2] - 52, panel[1] + 58
    dibujo.ellipse([nx - 30, ny - 30, nx + 30, ny + 30], fill=(8, 18, 30),
                   outline=(58, 84, 112), width=2)
    dibujo.polygon([(nx, ny - 20), (nx - 9, ny + 8), (nx + 9, ny + 8)], fill=DORADO)
    texto_en(dibujo, nx, ny + 10, "N", fuente(24, "Bold"), CREMA, ancla="ma")
    # Leyenda.
    y = panel[1] + 22
    for texto, color in leyenda:
        pastilla(dibujo, panel[0] + 22, y, texto, fuente(28, "Bold"), color,
                 alto=52, relleno_x=18)
        y += 64


def panel_inferior(lienzo):
    """Fondo del panel inferior de contadores/texto. Modifica en sitio."""
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle(INFERIOR, radius=26, fill=PANEL,
                             outline=(58, 84, 112), width=3)


def contador(lienzo, etiqueta, valor, unidad, color, progreso, x=MARGEN + 36,
             y=INFERIOR[1] + 30, ancho_barra=920):
    """Contador vivo grande con etiqueta, unidad y barra de progreso.

    Parámetros: lienzo, etiqueta, valor ya formateado, unidad, color,
    progreso 0–1 y posición. Modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    texto_en(dibujo, x, y, etiqueta, fuente(31, "SemiBold"), GRIS)
    f_valor = fuente(96, "ExtraBold")
    texto_en(dibujo, x, y + 44, valor, f_valor, color)
    texto_en(dibujo, x + ancho_texto(dibujo, valor, f_valor) + 18, y + 96,
             unidad, fuente(36, "Bold"), CREMA)
    by = y + 176
    dibujo.rounded_rectangle([x, by, x + ancho_barra, by + 16], radius=8,
                             fill=(30, 48, 70))
    if progreso > 0:
        dibujo.rounded_rectangle(
            [x, by, x + max(16, ancho_barra * min(1.0, progreso)), by + 16],
            radius=8, fill=color)


def texto_inferior(lienzo, lineas, y=INFERIOR[1] + 238, tamano=35, color=CREMA):
    """Líneas de explicación en el panel inferior, centradas.

    Parámetros: lienzo, lista de líneas ya partidas, y inicial, tamaño y
    color. Modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    for i, linea in enumerate(lineas):
        texto_en(dibujo, ANCHO / 2, y + i * (tamano + 12), linea,
                 fuente(tamano, "SemiBold"), color, ancla="ma")


def recta_discontinua(dibujo, p1, p2, fraccion, color=DORADO):
    """Línea recta discontinua entre dos puntos, dibujada hasta la fracción.

    Parámetros: dibujo, extremos en pantalla, fracción 0–1 y color.
    Modifica en sitio.
    """
    total = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    recorrido = total * min(1.0, fraccion)
    paso, hueco, d = 26, 16, 0.0
    while d < recorrido:
        u1, u2 = d / total, min(recorrido, d + paso) / total
        dibujo.line([(interpolar(p1[0], p2[0], u1), interpolar(p1[1], p2[1], u1)),
                     (interpolar(p1[0], p2[0], u2), interpolar(p1[1], p2[1], u2))],
                    fill=color, width=5)
        d += paso + hueco


# ---------------------------------------------------------------- gráfica

def curva_calles(medicion, clave):
    """Curva real de calles revisadas acumuladas contra nodos asentados.

    Parámetros: medición y clave del algoritmo. Devuelve: (xs, ys) en
    miles, muestreados a ~400 puntos; el total coincide con el contador
    de calles revisadas del modelo.
    """
    ady = adyacencia(medicion["nodos"], medicion["aristas"], dirigida=True)
    asentados = medicion[clave]["asentados"]
    acumulado, xs, ys = 0, [0.0], [0.0]
    for i, nodo in enumerate(asentados[:-1], start=1):
        acumulado += len(ady[nodo])
        xs.append(i / 1000)
        ys.append(acumulado / 1000)
    paso = max(1, len(xs) // 400)
    xs_s, ys_s = xs[::paso], ys[::paso]
    if xs_s[-1] != xs[-1]:
        xs_s.append(xs[-1])
        ys_s.append(ys[-1])
    return xs_s, ys_s


def area_degradada(lienzo, puntos, base_y, color):
    """Área bajo una curva con degradado vertical semitransparente.

    Parámetros: lienzo RGB, puntos de la curva en pantalla, y de la base
    (eje x) y color. Modifica en sitio.
    """
    if len(puntos) < 2:
        return
    x0 = int(min(p[0] for p in puntos))
    x1 = int(max(p[0] for p in puntos)) + 1
    y0 = int(min(p[1] for p in puntos))
    mascara = Image.new("L", (x1 - x0, int(base_y) - y0 + 1), 0)
    poligono = [(p[0] - x0, p[1] - y0) for p in puntos]
    poligono += [(puntos[-1][0] - x0, base_y - y0), (puntos[0][0] - x0, base_y - y0)]
    ImageDraw.Draw(mascara).polygon(poligono, fill=255)
    alto = mascara.height
    degradado = np.linspace(120, 12, alto)[:, None] * np.ones((1, mascara.width))
    alfa = (np.array(mascara, dtype=np.float32) / 255 * degradado).astype(np.uint8)
    capa = Image.new("RGBA", mascara.size, color + (0,))
    capa.putalpha(Image.fromarray(alfa, "L"))
    lienzo.paste(Image.alpha_composite(
        lienzo.crop((x0, y0, x1, y0 + alto)).convert("RGBA"), capa).convert("RGB"),
        (x0, y0))


def marcador(dibujo, x, y, color):
    """Marcador de dato: anillo crema con núcleo de color. Modifica en sitio."""
    dibujo.ellipse([x - 13, y - 13, x + 13, y + 13], fill=CREMA)
    dibujo.ellipse([x - 8, y - 8, x + 8, y + 8], fill=color)


def grafica_premium(lienzo, ctx, progreso):
    """Gráfica de la prueba medida: calles acumuladas contra nodos asentados.

    Parámetros: lienzo, contexto y progreso de dibujo de las curvas (0–1).
    Ejes con ticks en coma decimal y unidades, rejilla suave, áreas
    degradadas, curvas con halo, marcadores anillo+núcleo y etiquetas
    directas en pastilla. Modifica en sitio.
    """
    caja = (MARGEN, 940, ANCHO - MARGEN, 1876)
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle(caja, radius=26, fill=PANEL, outline=(58, 84, 112),
                            width=3)
    texto_en(dibujo, MARGEN + 36, 972, "La prueba medida",
             fuente(38, "ExtraBold"), CREMA)
    pastilla(dibujo, ANCHO - MARGEN - 36, 966, "misma escala · 14,1× menos",
             fuente(32, "ExtraBold"), DORADO, ancla="ra", alto=58)
    # Área de trazado.
    gx0, gy0, gx1, gy1 = 196, 1080, 972, 1620
    dibujo.rounded_rectangle([gx0 - 18, gy0 - 18, gx1 + 18, gy1 + 18], radius=18,
                            fill=PANEL_CLARO)
    x_max, y_max = 12.0, 24.0

    def a_px(x, y):
        """Convierte (nodos miles, calles miles) a píxeles de la gráfica."""
        return (gx0 + x / x_max * (gx1 - gx0), gy1 - y / y_max * (gy1 - gy0))

    # Rejilla y ticks (coma decimal, unidades en los títulos de eje).
    for xv in (0, 3, 6, 9, 12):
        px, _ = a_px(xv, 0)
        dibujo.line([px, gy0, px, gy1], fill=(44, 68, 94), width=2)
        texto_en(dibujo, px, gy1 + 26, f"{xv},0", fuente(28, "SemiBold"), GRIS,
                 ancla="ma")
    for yv in (0, 6, 12, 18, 24):
        _, py = a_px(0, yv)
        dibujo.line([gx0, py, gx1, py], fill=(44, 68, 94), width=2)
        texto_en(dibujo, gx0 - 24, py - 17, f"{yv},0", fuente(28, "SemiBold"),
                 GRIS, ancla="ra")
    dibujo.line([gx0, gy1, gx1, gy1], fill=GRIS, width=3)
    dibujo.line([gx0, gy0, gx0, gy1], fill=GRIS, width=3)
    texto_en(dibujo, (gx0 + gx1) / 2, gy1 + 68, "nodos asentados (miles)",
             fuente(31, "Bold"), CREMA, ancla="ma")
    # Título del eje y, girado.
    rotulo = Image.new("RGBA", (560, 44), (0, 0, 0, 0))
    ImageDraw.Draw(rotulo).text((280, 22), "calles revisadas (miles)",
                                font=fuente(31, "Bold"), fill=CREMA, anchor="mm")
    lienzo.paste(rotulo.rotate(90, expand=True), (58, (gy0 + gy1) // 2 - 280),
                 rotulo.rotate(90, expand=True))
    dibujo = ImageDraw.Draw(lienzo)
    # Curvas reales dibujándose en vivo.
    for clave, color in (("dijkstra", CIAN), ("astar", CORAL)):
        xs, ys = ctx.curvas[clave]
        n = max(2, int(len(xs) * min(1.0, progreso)))
        puntos = [a_px(x, y) for x, y in zip(xs[:n], ys[:n])]
        area_degradada(lienzo, puntos, gy1, color)
        dibujo = ImageDraw.Draw(lienzo)
        if len(puntos) >= 2:
            dibujo.line(puntos, fill=mezclar(color, FONDO, 0.45), width=11,
                        joint="curve")
            dibujo.line(puntos, fill=color, width=5, joint="curve")
        if progreso >= 0.98:
            ex, ey = a_px(xs[-1], ys[-1])
            marcador(dibujo, ex, ey, color)
    if progreso >= 0.98:
        # Etiquetas directas junto a cada extremo, sin solapes.
        xs, ys = ctx.curvas["dijkstra"]
        ex, ey = a_px(xs[-1], ys[-1])
        pastilla(dibujo, ex + 10, ey + 28, "Dijkstra · 23 560 calles",
                 fuente(30, "Bold"), CIAN, ancla="ra", alto=56)
        xs, ys = ctx.curvas["astar"]
        ex, ey = a_px(xs[-1], ys[-1])
        dibujo.line([(ex, ey), (ex + 120, ey - 150)], fill=CORAL, width=3)
        pastilla(dibujo, ex + 120, ey - 206, "A* · 1 668 calles",
                 fuente(30, "Bold"), CORAL, alto=56)
        texto_en(dibujo, ANCHO / 2, 1786,
                 "Misma ruta óptima de 4,32 km para los dos",
                 fuente(36, "ExtraBold"), DORADO, ancla="ma")


# ---------------------------------------------------------------- actos

class Contexto:
    """Estado compartido del render: medición, mundo, cifras y curvas."""

    def __init__(self):
        """Mide el modelo, construye el mundo y precalcula las curvas."""
        self.m = medir()
        self.mundo = Mundo(self.m)
        d, a = self.m["dijkstra"], self.m["astar"]
        self.cifras = {
            "ruta_km": d["distancia_m"] / 1000,
            "calles_d": d["calles_revisadas"], "calles_a": a["calles_revisadas"],
            "nodos_d": len(d["asentados"]), "nodos_a": len(a["asentados"]),
            "cociente": d["calles_revisadas"] / a["calles_revisadas"],
        }
        self.curvas = {clave: curva_calles(self.m, clave)
                       for clave in ("dijkstra", "astar")}
        self.centro_ruta = ((self.mundo.origen_px[0] + self.mundo.destino_px[0]) / 2,
                            (self.mundo.origen_px[1] + self.mundo.destino_px[1]) / 2)
        self.centro_mundo = (self.mundo.ancho / 2, self.mundo.alto / 2)


def camara(ctx, centro_a, centro_b, ancho_a, ancho_b, u):
    """Cámara interpolada con easing entre dos encuadres.

    Parámetros: contexto, centros y anchos visible inicial/final y avance.
    Devuelve: (centro, ancho_vista).
    """
    s = suavizar(u)
    centro = (interpolar(centro_a[0], centro_b[0], s),
              interpolar(centro_a[1], centro_b[1], s))
    return centro, interpolar(ancho_a, ancho_b, s)


def mapa_en_panel(lienzo, ctx, centro, ancho_vista, capas, leyenda,
                  pines=True, recta=0.0, panel=MAPA, etiquetas=True):
    """Compone el mapa en su panel con pines, etiquetas y adornos.

    Parámetros: lienzo, contexto, cámara, capas mundo, leyenda de colores,
    si se dibujan pines, fracción de la recta discontinua, panel destino y
    si se etiquetan los lugares. Modifica en sitio.
    """
    mundo = ctx.mundo
    imagen = mundo.vista(centro, ancho_vista, capas,
                         panel[2] - panel[0], panel[3] - panel[1])
    pegar_panel(lienzo, imagen, panel)
    dibujo = ImageDraw.Draw(lienzo)
    p_origen = mundo.a_panel(mundo.origen_px, centro, ancho_vista, panel)
    p_destino = mundo.a_panel(mundo.destino_px, centro, ancho_vista, panel)
    if recta > 0:
        recta_discontinua(dibujo, p_origen, p_destino, recta)
    def dentro(punto):
        """Verdadero si el punto cae dentro del panel (con margen)."""
        return (panel[0] + 30 <= punto[0] <= panel[2] - 30
                and panel[1] + 70 <= punto[1] <= panel[3] - 30)

    if pines:
        escala_pin = 1.0 if panel[2] - panel[0] > 700 else 0.62
        if dentro(p_origen):
            pin(dibujo, *p_origen, DORADO, escala=escala_pin)
        if dentro(p_destino):
            pin(dibujo, *p_destino, DORADO, escala=escala_pin)
    if etiquetas:
        if dentro(p_origen):
            etiqueta_lugar(dibujo, p_origen, "Catedral", DORADO, (-330, 56), panel)
        if dentro(p_destino):
            etiqueta_lugar(dibujo, p_destino, "Estadio Morelos", DORADO,
                           (-380, -124), panel)
    adornos_mapa(lienzo, mundo, centro, ancho_vista, panel, leyenda)
    return p_origen, p_destino


def fotograma(t, ctx):
    """Fotograma completo del vídeo en el instante t (segundos).

    Parámetros: t en [0, 60) y contexto. Devuelve: imagen RGB 1080×1920.
    Actos: gancho, problema, Dijkstra, A*, código, prueba, uso/veredicto,
    leyenda RUTA y tarjeta oficial exacta.
    """
    mundo, cifras = ctx.mundo, ctx.cifras
    total_d, total_a = cifras["calles_d"], cifras["calles_a"]

    # --- Tarjeta oficial exacta (57,2–60,0 s), fundido de entrada 0,3 s.
    if t >= 57.2:
        tarjeta = tarjeta_oficial().copy()
        if t < 57.5:
            previa = fotograma_leyenda(ctx)
            tarjeta = Image.blend(previa, tarjeta, suavizar((t - 57.2) / 0.3))
        return tarjeta
    # --- Leyenda de palabra clave (54,6–57,2 s).
    if t >= 54.6:
        return fotograma_leyenda(ctx)

    lienzo = Image.new("RGB", (ANCHO, ALTO), CARBON)
    cabecera_serie(lienzo)

    if t < 3.5:
        # Gancho: ambos frentes avanzando calle a calle + pregunta-promesa.
        u = t / 3.5
        n_d = int(suavizar(u) * 0.72 * total_d)
        n_a = int(suavizar(u) * 0.92 * total_a)
        capas = [mundo.capa_exploracion("dijkstra", n_d, CIAN),
                 mundo.frente("dijkstra", n_d, CIAN),
                 mundo.capa_exploracion("astar", n_a, CORAL),
                 mundo.frente("astar", n_a, CORAL, ultimas=260)]
        centro, ancho = camara(ctx, mundo.origen_px, ctx.centro_ruta,
                               1500, 2520, u)
        titulo(lienzo, "¿Quién revisa menos calles", "para llegar al estadio?",
               DORADO, avance=min(1, t / 0.5))
        mapa_en_panel(lienzo, ctx, centro, ancho, capas,
                      [("Dijkstra", CIAN), ("A*", CORAL)])
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Dos algoritmos buscan la ruta más corta",
                                "en las calles reales de Morelia.",
                                "Misma ruta óptima… trabajo muy distinto."],
                       y=INFERIOR[1] + 52, tamano=40)
    elif t < 10.0:
        # El problema real: de la Catedral al Estadio, ruta más corta.
        u = (t - 3.5) / 6.5
        centro, ancho = camara(ctx, ctx.centro_ruta, ctx.centro_ruta,
                               2520, 1720, u)
        titulo(lienzo, "El problema: llegar de la Catedral",
               "al Estadio Morelos", DORADO, avance=min(1, (t - 3.5) / 0.5))
        recta = suavizar((t - 4.6) / 1.6)
        p_o, p_d = mapa_en_panel(lienzo, ctx, centro, ancho, [], [],
                                 recta=recta)
        if recta > 0.55:
            dibujo = ImageDraw.Draw(lienzo)
            medio = ((p_o[0] + p_d[0]) / 2, (p_o[1] + p_d[1]) / 2)
            pastilla(dibujo, medio[0] - 190, medio[1] - 30,
                     "en línea recta: 3,55 km", fuente(30, "Bold"), DORADO,
                     ancla="ma", alto=56)
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Hay que ir por la ruta más corta entre",
                                "64 115 cruces y 77 782 tramos de calles",
                                "reales de Morelia. ¿Por dónde?"],
                       y=INFERIOR[1] + 52, tamano=40)
    elif t < 21.0:
        # Dijkstra en palabras llanas: crece en todas direcciones.
        u_explora = suavizar((t - 10.6) / 9.0)
        n_d = int(u_explora * total_d)
        capas = [mundo.capa_exploracion("dijkstra", n_d, CIAN),
                 mundo.frente("dijkstra", n_d, CIAN)]
        if t >= 19.6:
            capas.append(mundo.capa_ruta(suavizar((t - 19.6) / 1.0)))
        centro, ancho = camara(ctx, mundo.origen_px, ctx.centro_mundo,
                               1500, 2620, (t - 10.0) / 10.0)
        titulo(lienzo, "Dijkstra: explora en", "todas direcciones", CIAN,
               avance=min(1, (t - 10.0) / 0.5))
        mapa_en_panel(lienzo, ctx, centro, ancho, capas,
                      [("Dijkstra", CIAN), ("ruta óptima", DORADO)])
        panel_inferior(lienzo)
        contador(lienzo, "Calles revisadas por Dijkstra", fmt_numero(n_d),
                 "calles", CIAN, n_d / total_d)
        if t < 19.6:
            texto_inferior(lienzo, ["Siempre sigue por lo más barato hasta",
                                    "ahora. No sabe dónde está la meta."])
        else:
            texto_inferior(lienzo, ["Llegó: ruta óptima de 4,32 km,",
                                    "revisando 23 560 calles."])
    elif t < 32.0:
        # A* en palabras llanas: estima lo que falta y apunta al destino.
        u_explora = suavizar((t - 21.6) / 6.0)
        n_a = int(u_explora * total_a)
        capas = [mundo.capa_exploracion("astar", n_a, CORAL),
                 mundo.frente("astar", n_a, CORAL, ultimas=300)]
        if t >= 27.6:
            capas.append(mundo.capa_ruta(suavizar((t - 27.6) / 1.0)))
        centro, ancho = camara(ctx, ctx.centro_mundo, ctx.centro_ruta,
                               2620, 1980, (t - 21.0) / 10.0)
        titulo(lienzo, "A*: estima lo que falta", "y apunta al destino", CORAL,
               avance=min(1, (t - 21.0) / 0.5))
        mapa_en_panel(lienzo, ctx, centro, ancho, capas,
                      [("A*", CORAL), ("ruta óptima", DORADO)],
                      recta=suavizar((t - 21.4) / 1.2))
        panel_inferior(lienzo)
        contador(lienzo, "Calles revisadas por A*", fmt_numero(n_a),
                 "calles", CORAL, n_a / total_a)
        if t < 27.6:
            texto_inferior(lienzo, ["Suma la distancia en línea recta a la",
                                    "meta: apunta hacia el estadio."])
        else:
            texto_inferior(lienzo, ["Ya llegó, con la misma ruta de 4,32 km",
                                    "y solo 1 668 calles revisadas."])
    elif t < 38.0:
        # Código breve a mitad, traducido línea a línea.
        capas = [mundo.capa_exploracion("dijkstra", total_d, CIAN),
                 mundo.capa_exploracion("astar", total_a, CORAL),
                 mundo.capa_ruta(1.0)]
        titulo(lienzo, "La diferencia está", "en una sola línea", DORADO,
               avance=min(1, (t - 32.0) / 0.5))
        mapa_en_panel(lienzo, ctx, ctx.centro_mundo, 2620, capas,
                      [("Dijkstra", CIAN), ("A*", CORAL)])
        # Atenuar el mapa tras la tarjeta de código.
        velo = Image.new("RGBA", (MAPA[2] - MAPA[0], MAPA[3] - MAPA[1]),
                         (5, 10, 18, 150))
        zona = lienzo.crop(MAPA).convert("RGBA")
        lienzo.paste(Image.alpha_composite(zona, velo).convert("RGB"),
                     (MAPA[0], MAPA[1]))
        dibujo = ImageDraw.Draw(lienzo)
        tarjeta = (MARGEN, 720, ANCHO - MARGEN, 1430)
        dibujo.rounded_rectangle(tarjeta, radius=28, fill=(10, 20, 34),
                                 outline=DORADO, width=3)
        texto_en(dibujo, MARGEN + 40, 806, "La prioridad de cada calle:",
                 fuente(36, "ExtraBold"), CREMA)
        f_mono = fuente_mono(39)
        texto_en(dibujo, MARGEN + 40, 896, "# Dijkstra", f_mono, CIAN)
        texto_en(dibujo, MARGEN + 40, 950, "prioridad = costo_recorrido",
                 f_mono, CREMA)
        texto_en(dibujo, MARGEN + 40, 1030, "«sigue por lo más barato hasta ahora»",
                 fuente(33, "SemiBold"), GRIS)
        texto_en(dibujo, MARGEN + 40, 1120, "# A*", f_mono, CORAL)
        texto_en(dibujo, MARGEN + 40, 1174, "prioridad = costo_recorrido + recta",
                 f_mono, CREMA)
        texto_en(dibujo, MARGEN + 40, 1254,
                 "«…y además estima lo que falta»",
                 fuente(33, "SemiBold"), GRIS)
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Esa estimación (la recta a la meta) es",
                                "toda la diferencia entre los dos."],
                       y=INFERIOR[1] + 84, tamano=40)
    elif t < 47.0:
        # Prueba medida: mini-mapas misma escala + gráfica premium.
        titulo(lienzo, "Misma ruta óptima:", "14,1× menos trabajo", DORADO,
               avance=min(1, (t - 38.0) / 0.5))
        ancho_mini = (ANCHO - 2 * MARGEN - 24) // 2
        for i, (clave, color, nombre, calles) in enumerate((
                ("dijkstra", CIAN, "Dijkstra", total_d),
                ("astar", CORAL, "A*", total_a))):
            panel = (MARGEN + i * (ancho_mini + 24), 316,
                     MARGEN + i * (ancho_mini + 24) + ancho_mini, 916)
            capas = [mundo.capa_exploracion(
                clave, cifras["calles_d"] if clave == "dijkstra" else total_a,
                color),
                mundo.capa_ruta(1.0)]
            mapa_en_panel(lienzo, ctx, ctx.centro_mundo, 2620, capas, [],
                          panel=panel, etiquetas=False)
            dibujo = ImageDraw.Draw(lienzo)
            pastilla(dibujo, panel[0] + 18, panel[1] + 18,
                     f"{nombre} · {fmt_numero(calles)}", fuente(29, "Bold"),
                     color, alto=54)
        grafica_premium(lienzo, ctx, suavizar((t - 38.8) / 5.6))
    else:
        # Para qué sirve + veredicto: pulso recorriendo la ruta dorada.
        u = (t - 47.0) / 7.6
        pulso = (t - 47.4) / 5.6
        capas = [mundo.capa_exploracion("astar", total_a, CORAL),
                 mundo.capa_ruta(1.0, pulso=pulso if 0 <= pulso <= 1 else None)]
        centro = (ctx.centro_ruta[0] + 60 * math.sin(u * math.pi),
                  ctx.centro_ruta[1])
        titulo(lienzo, "Así calcula tu app", "de mapas y tu GPS", DORADO,
               avance=min(1, (t - 47.0) / 0.5))
        mapa_en_panel(lienzo, ctx, centro, 1980, capas,
                      [("A*", CORAL), ("ruta óptima · 4,32 km", DORADO)])
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Veredicto: A* no hace trampa. Misma ruta",
                                "óptima de 4,32 km revisando 14,1× menos",
                                "calles, porque estima lo que falta."],
                       y=INFERIOR[1] + 52, tamano=40)
    return lienzo


def fotograma_leyenda(ctx):
    """Leyenda grande de palabra clave RUTA, antes de la tarjeta oficial."""
    lienzo = Image.new("RGB", (ANCHO, ALTO), (24, 10, 16))
    # Halo vino suave tras el texto.
    halo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse([-320, 420, ANCHO + 320, 1560],
                                 fill=VINO + (110,))
    halo = halo.filter(ImageFilter.GaussianBlur(160))
    lienzo.paste(Image.alpha_composite(lienzo.convert("RGBA"), halo)
                 .convert("RGB"), (0, 0))
    cabecera_serie(lienzo)
    dibujo = ImageDraw.Draw(lienzo)
    texto_en(dibujo, ANCHO / 2, 560, "Comenta", fuente(104, "ExtraBold"),
             CREMA, ancla="ma")
    caja = pastilla(dibujo, ANCHO / 2, 700, "RUTA", fuente(128, "ExtraBold"),
                    DORADO, fondo=DORADO, texto_color=(24, 10, 16), ancla="ma",
                    relleno_x=72, alto=196)
    texto_en(dibujo, ANCHO / 2, 990, "y te compartimos la simulación",
             fuente(56, "ExtraBold"), CREMA, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1076, "y su código público en GitHub",
             fuente(56, "ExtraBold"), CREMA, ancla="ma")
    return lienzo


# ---------------------------------------------------------------- salidas

def sonido_eventos(ruta):
    """Genera la pista de sonido de eventos (sintetizada, suave) en WAV.

    Parámetros: ruta de salida. Blips al fijar el problema, campana breve
    al llegar cada algoritmo y golpe suave en el veredicto. La música es
    una pista aparte que se mezcla al final.
    """
    sr = 48_000
    pista = np.zeros(int(DURACION_S * sr), dtype=np.float32)

    def tono(inicio, frecuencia, duracion, volumen, decaimiento=6.0):
        """Suma un tono senoidal con envolvente exponencial a la pista."""
        n = int(duracion * sr)
        tt = np.arange(n) / sr
        envolvente = np.exp(-decaimiento * tt) * np.minimum(1, tt * 200)
        i0 = int(inicio * sr)
        pista[i0:i0 + n] += (volumen * envolvente
                             * np.sin(2 * np.pi * frecuencia * tt)).astype(np.float32)

    tono(4.4, 880, 0.35, 0.16)          # pin / recta del problema
    tono(19.8, 1318, 0.7, 0.20)         # Dijkstra llega
    tono(20.05, 1760, 0.7, 0.14)
    tono(27.8, 1568, 0.7, 0.20)         # A* llega
    tono(28.05, 2093, 0.7, 0.14)
    tono(52.0, 196, 0.9, 0.22, decaimiento=4.0)   # veredicto
    tono(54.7, 1046, 0.5, 0.14)         # leyenda RUTA
    pcm = np.clip(pista, -1, 1)
    estereo = np.stack([pcm, pcm], axis=1)
    with open(ruta, "wb") as f:
        datos = (estereo * 32767).astype("<i2").tobytes()
        f.write(b"RIFF" + (36 + len(datos)).to_bytes(4, "little") + b"WAVEfmt ")
        f.write((16).to_bytes(4, "little") + (1).to_bytes(2, "little")
                + (2).to_bytes(2, "little") + sr.to_bytes(4, "little")
                + (sr * 4).to_bytes(4, "little") + (4).to_bytes(2, "little")
                + (16).to_bytes(2, "little") + b"data"
                + len(datos).to_bytes(4, "little") + datos)


def portada(ctx):
    """Portada 1080×1920: gancho con ambos frentes y cifra héroe.

    Parámetros: contexto. Devuelve: imagen RGB.
    """
    img = fotograma(3.2, ctx)
    dibujo = ImageDraw.Draw(img)
    dibujo.rounded_rectangle([MARGEN, 1560, ANCHO - MARGEN, 1840], radius=28,
                             fill=(8, 18, 30), outline=DORADO, width=3)
    texto_en(dibujo, ANCHO / 2, 1596, "Dijkstra contra A* en Morelia",
             fuente(52, "ExtraBold"), CREMA, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1676, "14,1× menos calles revisadas",
             fuente(52, "ExtraBold"), DORADO, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1756, "misma ruta óptima de 4,32 km",
             fuente(38, "SemiBold"), GRIS, ancla="ma")
    return img


def mosaico(ctx):
    """Mosaico 4×2 de fotogramas clave para leer el diseño de un vistazo."""
    instantes = [1.5, 6.0, 15.0, 26.0, 35.0, 42.0, 50.0, 56.0]
    hoja = Image.new("RGB", (4 * 540, 2 * 960), CARBON)
    for i, t in enumerate(instantes):
        mini = fotograma(t, ctx).resize((540, 960), Image.LANCZOS)
        hoja.paste(mini, ((i % 4) * 540, (i // 4) * 960))
    return hoja


def renderizar_video(ctx, ruta_video, ruta_eventos):
    """Renderiza los 1 800 fotogramas y los codifica con ffmpeg (H.264).

    Parámetros: contexto, ruta del MP4 sin música y del WAV de eventos.
    El MP4 lleva la pista de eventos; la música se mezcla después.
    """
    sonido_eventos(ruta_eventos)
    comando = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}",
        "-r", str(FPS), "-i", "-",
        "-i", str(ruta_eventos),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-t", str(DURACION_S), str(ruta_video),
    ]
    proceso = subprocess.Popen(comando, stdin=subprocess.PIPE)
    total = int(DURACION_S * FPS)
    for i in range(total):
        proceso.stdin.write(fotograma(i / FPS, ctx).tobytes())
        if i % 300 == 0:
            print(f"fotograma {i}/{total}", flush=True)
    proceso.stdin.close()
    proceso.wait()
    if proceso.returncode != 0:
        raise RuntimeError("ffmpeg falló al codificar el vídeo")


def mezclar_musica(ruta_video, ruta_musica, ruta_final):
    """Mezcla música + eventos y normaliza el conjunto a -14 LUFS.

    Parámetros: MP4 con eventos, pista musical WAV y MP4 final.
    La música entra con fundido de salida en la tarjeta oficial.
    """
    filtro = (
        "[1:a]atrim=0:60,afade=t=out:st=57.4:d=2.4,volume=0.92[mus];"
        "[0:a][mus]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-14.4:TP=-1.5:LRA=11[a]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(ruta_video),
         "-i", str(ruta_musica), "-filter_complex", filtro,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-t", str(DURACION_S),
         str(ruta_final)], check=True)


def main():
    """Punto de entrada: --rapido para diseño, o render completo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rapido", action="store_true",
                        help="solo fotogramas, mosaico y portada")
    parser.add_argument("--musica", type=Path, default=None,
                        help="pista musical WAV para el vídeo final")
    args = parser.parse_args()
    ctx = Contexto()
    print("cifras:", ctx.cifras)
    for t in (1.5, 6.0, 15.0, 26.0, 35.0, 42.0, 50.0, 56.0, 58.5):
        fotograma(t, ctx).save(AQUI / f"frame-t{t:04.1f}.png")
    mosaico(ctx).save(AQUI / "dijkstra-vs-astar-mosaico-v200.png")
    portada(ctx).save(AQUI / "dijkstra-vs-astar-portada-v200.png")
    print("fotogramas, mosaico y portada listos")
    if args.rapido:
        return
    sin_musica = AQUI / "dijkstra-vs-astar-9x16-v200-sin-musica.mp4"
    eventos = AQUI / "eventos-v200.wav"
    renderizar_video(ctx, sin_musica, eventos)
    print("vídeo sin música:", sin_musica)
    if args.musica:
        final = AQUI / "dijkstra-vs-astar-9x16-v200.mp4"
        mezclar_musica(sin_musica, args.musica, final)
        print("vídeo final:", final)


if __name__ == "__main__":
    main()
