"""
Extrae la aureola y las alas de "Pacman god.jpg" para el Pac-Man con la baya god.

En la hoja las alas están sueltas y algunas cortadas por el borde, así que en lugar de
usar cada cuadro se toma una aureola y un par de alas completas (del primer cuadro de
la fila "arriba"). El juego las coloca sobre el Pac-Man normal, que ya tiene el color y
el tamaño de cada jugador. Resultado en assets/sprites/pacman_god/:

    python tools/preparar_pacman_god.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "Pacman god.jpg")
DESTINO  = os.path.join(BASE, "pacman_god")
UMBRAL_FONDO = 45

# Zonas de la hoja (x, y, ancho, alto) con cada pieza completa
PIEZAS = {
    "aureola.png": (110, 586, 115, 48),     # las dos barras de la aureola
    "ala_izq.png": (18, 600, 64, 98),
    "ala_der.png": (252, 600, 64, 98),
}


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    hoja = pygame.image.load(ORIGINAL).convert()
    hoja_a = hoja.convert_alpha()
    os.makedirs(DESTINO, exist_ok=True)
    for nombre, zona in PIEZAS.items():
        zona  = pygame.Rect(zona)
        parte = hoja.subsurface(zona)
        mask  = pygame.mask.from_threshold(parte, (0, 0, 0), (UMBRAL_FONDO,) * 3 + (255,))
        mask.invert()                                # 1 = dibujo, 0 = fondo
        # Solo la pieza principal de la zona (descarta trozos del cuerpo o de otra ala)
        piezas = sorted(mask.connected_components(), key=lambda m: m.count(), reverse=True)
        principal = piezas[0]
        if nombre == "aureola.png":                  # la aureola son 2 barras separadas
            for extra in piezas[1:2]:
                principal.draw(extra, (0, 0))
        rects = principal.get_bounding_rects()
        bbox  = rects[0].unionall(rects[1:])
        solo  = pygame.mask.Mask(bbox.size)
        solo.draw(principal, (-bbox.x, -bbox.y))
        img = pygame.Surface(bbox.size, pygame.SRCALPHA)
        solo.to_surface(img, setsurface=hoja_a.subsurface(bbox.move(zona.topleft)),
                        unsetcolor=(0, 0, 0, 0))
        pygame.image.save(img, os.path.join(DESTINO, nombre))
        print(f"{nombre}: {bbox.size}")
    pygame.quit()


if __name__ == "__main__":
    main()
