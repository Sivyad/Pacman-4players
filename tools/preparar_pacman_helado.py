"""
Genera los sprites de Pac-Man congelado a partir de "Sprite Sheet de Pac-Man Helado.png".

La hoja tiene 4 filas (derecha, izquierda, arriba, abajo) y 3 columnas (boca abierta,
media, cerrada), con fondo negro. Este script quita el fondo, separa los 12 cuadros y
los alinea con el círculo cerrado, para que coincidan con el Pac-Man normal:

    python tools/preparar_pacman_helado.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "Sprite Sheet de Pac-Man Helado.png")
DESTINO  = os.path.join(BASE, "pacman_helado")

FILAS    = ["right", "left", "up", "down"]
UMBRAL_FONDO = 30
# Lienzo de salida: el círculo de Pac-Man ocupa 52 px y su centro queda en (32, 32);
# debajo sobra espacio para los carámbanos.
LIENZO   = (64, 84)
CIRCULO  = 52
CENTRO   = 32


def bandas(conteos, min_hueco=3):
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


def separar_filas(mask, w, h):
    perfil = [sum(mask.get_at((x, y)) for x in range(0, w, 2)) for y in range(h)]
    filas = bandas(perfil)
    # Si dos filas quedaron juntas (carámbanos que se tocan), cortar por la línea más vacía
    while len(filas) < len(FILAS):
        y0, y1 = max(filas, key=lambda b: b[1] - b[0])
        medio = range(y0 + (y1 - y0) // 3, y1 - (y1 - y0) // 3)
        corte = min(medio, key=lambda y: perfil[y])
        i = filas.index((y0, y1))
        filas[i:i + 1] = [(y0, corte - 1), (corte + 1, y1)]
    return filas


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
    for (y0, y1), facing in zip(separar_filas(mask, w, h), FILAS):
        perfil = [sum(mask.get_at((x, y)) for y in range(y0, y1 + 1, 2)) for x in range(w)]
        cuadros = []
        for x0, x1 in bandas(perfil):
            caja  = pygame.Rect(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
            parte = pygame.mask.Mask(caja.size)
            parte.draw(mask, (-caja.x, -caja.y))
            rects = parte.get_bounding_rects()
            bbox  = rects[0].unionall(rects[1:]).move(caja.topleft)
            cuadros.append(bbox)
        cerrado   = cuadros[2]                       # círculo de referencia de esta fila
        carambano = cerrado.height - cerrado.width   # lo que cuelga bajo el cuerpo
        borde     = CENTRO - CIRCULO // 2            # borde del círculo en el lienzo
        for frame, bbox in enumerate(cuadros):
            cuerpo_alto = bbox.height - carambano
            # El cuerpo (sin carámbanos) debe medir lo mismo que el círculo de Pac-Man
            if facing in ("right", "left") and frame != 2:
                escala = CIRCULO / cuerpo_alto
            else:
                escala = CIRCULO / bbox.width
            dw, dh = round(bbox.width * escala), round(bbox.height * escala)
            dibujo = pygame.transform.smoothscale(limpia.subsurface(bbox), (dw, dh))
            if facing == "right":                    # cuerpo a la izquierda, boca a la derecha
                x, y = borde, borde
            elif facing == "left":                   # cuerpo a la derecha
                x, y = borde + CIRCULO - dw, borde
            elif facing == "up" and frame != 2:      # boca arriba: cuerpo apoyado abajo
                x, y = CENTRO - dw // 2, borde + CIRCULO - round(cuerpo_alto * escala)
            else:
                x, y = CENTRO - dw // 2, borde
            lienzo = pygame.Surface(LIENZO, pygame.SRCALPHA)
            lienzo.blit(dibujo, (x, y))
            nombre = f"{facing}_{frame}.png"
            pygame.image.save(lienzo, os.path.join(DESTINO, nombre))
            print(f"{facing} cuadro {frame}: {bbox.size} -> pacman_helado/{nombre}")
    pygame.quit()


if __name__ == "__main__":
    main()
