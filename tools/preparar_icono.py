"""
Genera el icono de la ventana (assets/sprites/icono.png) a partir de "Icono de juego.jpg".

Quita el fondo negro que toca el borde de la imagen (el ojo, negro pero encerrado en el
cuerpo, se conserva), recorta el margen sobrante y lo deja cuadrado de 64×64:

    python tools/preparar_icono.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "Icono de juego.jpg")
DESTINO  = os.path.join(BASE, "icono.png")
UMBRAL_FONDO = 45
LADO     = 64
MARGEN   = 0.04            # aire alrededor del dibujo, en fracción del lado


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    img = pygame.image.load(ORIGINAL).convert()
    w, h = img.get_size()

    oscuro = pygame.mask.from_threshold(img, (0, 0, 0), (UMBRAL_FONDO,) * 3 + (255,))
    fondo  = oscuro.connected_component((0, 0))     # negro unido al borde = fondo
    dibujo = fondo.copy()
    dibujo.invert()

    limpia = pygame.Surface((w, h), pygame.SRCALPHA)
    dibujo.to_surface(limpia, setsurface=img.convert_alpha(), unsetcolor=(0, 0, 0, 0))

    rects = dibujo.get_bounding_rects()
    bbox  = rects[0].unionall(rects[1:])
    lado  = round(max(bbox.size) * (1 + 2 * MARGEN))
    cuadro = pygame.Rect(0, 0, lado, lado)
    cuadro.center = bbox.center
    icono = pygame.Surface((lado, lado), pygame.SRCALPHA)
    icono.blit(limpia, (-cuadro.x, -cuadro.y))
    pygame.image.save(pygame.transform.smoothscale(icono, (LADO, LADO)), DESTINO)
    print(f"dibujo {bbox.size} de {w}x{h} -> icono.png ({LADO}x{LADO})")
    pygame.quit()


if __name__ == "__main__":
    main()
