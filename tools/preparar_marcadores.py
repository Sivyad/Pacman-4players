"""
Genera los marcadores de jugador (1P, 2P, P3, P4) a partir de "numeros de jugadores.jpg".

La imagen tiene los 4 marcadores en fila sobre fondo casi negro. Este script quita el
fondo (y la sombra negra), recorta cada marcador y lo guarda en
assets/sprites/marcadores/p1.png … p4.png con 64 px de alto:

    python tools/preparar_marcadores.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "numeros de jugadores.jpg")
DESTINO  = os.path.join(BASE, "marcadores")
UMBRAL_FONDO = 35       # fondo (10,10,10) y sombra negra; los bordes oscuros de color se conservan
ALTO     = 64


def bandas(conteos, min_hueco=4):
    out, inicio, hueco, fin = [], None, 0, 0
    for i, v in enumerate(conteos):
        if v > 0:
            if inicio is None:
                inicio = i
            hueco, fin = 0, i
        elif inicio is not None:
            hueco += 1
            if hueco >= min_hueco:
                out.append((inicio, fin))
                inicio = None
    if inicio is not None:
        out.append((inicio, fin))
    return out


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    hoja = pygame.image.load(ORIGINAL).convert()
    w, h = hoja.get_size()
    mask = pygame.mask.from_threshold(hoja, (0, 0, 0), (UMBRAL_FONDO,) * 3 + (255,))
    mask.invert()                                    # 1 = dibujo, 0 = fondo
    limpia = pygame.Surface((w, h), pygame.SRCALPHA)
    mask.to_surface(limpia, setsurface=hoja.convert_alpha(), unsetcolor=(0, 0, 0, 0))

    os.makedirs(DESTINO, exist_ok=True)
    columnas = bandas([sum(mask.get_at((x, y)) for y in range(0, h, 2)) for x in range(w)])
    for jugador, (x0, x1) in enumerate(columnas[:4], start=1):
        caja  = pygame.Rect(x0, 0, x1 - x0 + 1, h)
        parte = pygame.mask.Mask(caja.size)
        parte.draw(mask, (-caja.x, 0))
        rects = parte.get_bounding_rects()
        bbox  = rects[0].unionall(rects[1:]).move(caja.topleft)
        ancho = round(bbox.width * ALTO / bbox.height)
        img   = pygame.transform.smoothscale(limpia.subsurface(bbox), (ancho, ALTO))
        pygame.image.save(img, os.path.join(DESTINO, f"p{jugador}.png"))
        print(f"p{jugador}: {bbox.size} -> marcadores/p{jugador}.png ({ancho}x{ALTO})")
    pygame.quit()


if __name__ == "__main__":
    main()
