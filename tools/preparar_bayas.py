"""
Genera los sprites de bayas que usa el juego a partir de las imágenes originales.

Las originales tienen fondo negro (no transparente) y son muy grandes; este script
quita el fondo, recorta el dibujo y lo guarda en 64x64 en assets/sprites/bayas/.
Ejecutar de nuevo si se cambian las imágenes originales:

    python tools/preparar_bayas.py
"""

import os
import pygame

BASE    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
DESTINO = os.path.join(BASE, "bayas")
TAMANO  = 64
UMBRAL_FONDO = 30   # píxeles con brillo menor se consideran fondo (no es negro puro)

# archivo original -> (nombre de salida, conservar solo la figura más grande)
BAYAS = {
    "Baya de hielo.png":  ("hielo.png",     False),
    "Baya invisible.png": ("invisible.png", False),
    "Baya god.png":       ("god.png",       False),
    "Baya gigante.png":   ("gigante.png",   True),   # descarta los rayos sueltos
}


def quitar_fondo(img):
    img = img.convert_alpha()
    pixels = pygame.PixelArray(img)
    w, h = img.get_size()
    for x in range(w):
        for y in range(h):
            c = img.unmap_rgb(pixels[x, y])
            if max(c.r, c.g, c.b) < UMBRAL_FONDO:
                pixels[x, y] = (0, 0, 0, 0)
    del pixels
    return img


def solo_figura_principal(img):
    mask = pygame.mask.from_surface(img).connected_component()
    limpia = pygame.Surface(img.get_size(), pygame.SRCALPHA)
    mask.to_surface(limpia, setsurface=img, unsetcolor=(0, 0, 0, 0))
    return limpia


def ajustar(img):
    dibujo = img.subsurface(img.get_bounding_rect(min_alpha=1)).copy()
    escala = TAMANO / max(dibujo.get_size())
    w = max(1, round(dibujo.get_width() * escala))
    h = max(1, round(dibujo.get_height() * escala))
    dibujo = pygame.transform.smoothscale(dibujo, (w, h))
    final = pygame.Surface((TAMANO, TAMANO), pygame.SRCALPHA)
    final.blit(dibujo, ((TAMANO - w) // 2, (TAMANO - h) // 2))
    return final


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    os.makedirs(DESTINO, exist_ok=True)
    for original, (salida, figura_principal) in BAYAS.items():
        img = quitar_fondo(pygame.image.load(os.path.join(BASE, original)))
        if figura_principal:
            img = solo_figura_principal(img)
        pygame.image.save(ajustar(img), os.path.join(DESTINO, salida))
        print(f"{original} -> bayas/{salida}")
    pygame.quit()


if __name__ == "__main__":
    main()
