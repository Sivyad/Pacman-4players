"""
Genera los sprites de Pac-Man con la baya gigante a partir de "Pacman baya grande.jpg".

La hoja tiene 4 filas (derecha, izquierda, arriba, abajo) y 3 columnas (boca abierta,
media, cerrada), con fondo negro y estrellitas sueltas alrededor. Este script quita el
fondo, se queda solo con las 12 figuras grandes (descarta las estrellas) y las alinea
con el círculo cerrado, para que coincidan con el Pac-Man normal:

    python tools/preparar_pacman_gigante.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "Pacman baya grande.jpg")
DESTINO  = os.path.join(BASE, "pacman_gigante")

FILAS        = ["right", "left", "up", "down"]
UMBRAL_FONDO = 45
LIENZO, CIRCULO, CENTRO = (64, 64), 52, 32


def recortar_pegados(pieza, bbox, minimo=0.06):
    """Quita bordes con muy pocos píxeles: estrellitas pegadas a la figura."""
    cols = [sum(pieza.get_at((x, y)) for y in range(bbox.top, bbox.bottom))
            for x in range(bbox.left, bbox.right)]
    filas = [sum(pieza.get_at((x, y)) for x in range(bbox.left, bbox.right))
             for y in range(bbox.top, bbox.bottom)]
    def limites(conteos):
        corte = max(conteos) * minimo
        dentro = [i for i, v in enumerate(conteos) if v > corte]
        return dentro[0], dentro[-1]
    x0, x1 = limites(cols)
    y0, y1 = limites(filas)
    return pygame.Rect(bbox.left + x0, bbox.top + y0, x1 - x0 + 1, y1 - y0 + 1)


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    hoja = pygame.image.load(ORIGINAL).convert()
    w, h = hoja.get_size()
    mask = pygame.mask.from_threshold(hoja, (0, 0, 0), (UMBRAL_FONDO,) * 3 + (255,))
    mask.invert()                                    # 1 = dibujo, 0 = fondo
    hoja_a = hoja.convert_alpha()

    # Las 12 figuras más grandes son los Pac-Man; lo demás son estrellas y destellos
    piezas = sorted(mask.connected_components(), key=lambda m: m.count(), reverse=True)[:12]
    figuras = []
    for pieza in piezas:
        rects = pieza.get_bounding_rects()
        figuras.append((recortar_pegados(pieza, rects[0].unionall(rects[1:])), pieza))

    # Ordenar en cuadrícula: 4 filas por altura, 3 columnas por posición horizontal
    figuras.sort(key=lambda f: f[0].centery)
    grilla = [sorted(figuras[i:i + 3], key=lambda f: f[0].centerx) for i in range(0, 12, 3)]

    os.makedirs(DESTINO, exist_ok=True)
    borde = CENTRO - CIRCULO // 2
    for facing, fila in zip(FILAS, grilla):
        for frame, (bbox, pieza) in enumerate(fila):
            solo = pygame.mask.Mask(bbox.size)
            solo.draw(pieza, (-bbox.x, -bbox.y))
            if frame == 2:
                # Boca cerrada = círculo: lo que quede fuera es una estrellita pegada
                bbox = recortar_pegados(pieza, bbox, minimo=0.2)
                solo = pygame.mask.Mask(bbox.size)
                solo.draw(pieza, (-bbox.x, -bbox.y))
                disco = pygame.Surface(bbox.size, pygame.SRCALPHA)
                pygame.draw.ellipse(disco, (255, 255, 255, 255), disco.get_rect().inflate(6, 6))
                circulo = pygame.mask.from_surface(disco)
                solo = solo.overlap_mask(circulo, (0, 0))
            dibujo = pygame.Surface(bbox.size, pygame.SRCALPHA)
            solo.to_surface(dibujo, setsurface=hoja_a.subsurface(bbox), unsetcolor=(0, 0, 0, 0))
            # El cuerpo debe medir lo mismo que el círculo: alto si mira a los lados, ancho si no
            lado   = bbox.height if facing in ("right", "left") else bbox.width
            escala = CIRCULO / lado
            dw, dh = round(bbox.width * escala), round(bbox.height * escala)
            dibujo = pygame.transform.smoothscale(dibujo, (dw, dh))
            if facing == "right":                    # cuerpo a la izquierda
                x, y = borde, CENTRO - dh // 2
            elif facing == "left":                   # cuerpo a la derecha
                x, y = borde + CIRCULO - dw, CENTRO - dh // 2
            elif facing == "up":                     # boca arriba: cuerpo apoyado abajo
                x, y = CENTRO - dw // 2, borde + CIRCULO - dh
            else:                                    # boca abajo: cuerpo apoyado arriba
                x, y = CENTRO - dw // 2, borde
            lienzo = pygame.Surface(LIENZO, pygame.SRCALPHA)
            lienzo.blit(dibujo, (x, y))
            pygame.image.save(lienzo, os.path.join(DESTINO, f"{facing}_{frame}.png"))
        print(f"{facing}: {[f[0].size for f in fila]}")

    # Estrellas sueltas de la hoja: el brillo alrededor del Pac-Man gigante.
    # Se descartan puntitos de 1 px y piezas deformes (estrellas con algo pegado).
    carpeta = os.path.join(DESTINO, "estrellas")
    os.makedirs(carpeta, exist_ok=True)
    for viejo in os.listdir(carpeta):
        os.remove(os.path.join(carpeta, viejo))
    sueltas = sorted(mask.connected_components(), key=lambda m: m.count(), reverse=True)[12:]
    n = 0
    for pieza in sueltas:
        rects = pieza.get_bounding_rects()
        bbox  = rects[0].unionall(rects[1:])
        if pieza.count() < 450 or not 0.75 <= bbox.width / bbox.height <= 1.33:
            continue
        solo = pygame.mask.Mask(bbox.size)
        solo.draw(pieza, (-bbox.x, -bbox.y))
        estrella = pygame.Surface(bbox.size, pygame.SRCALPHA)
        solo.to_surface(estrella, setsurface=hoja_a.subsurface(bbox), unsetcolor=(0, 0, 0, 0))
        pygame.image.save(estrella, os.path.join(carpeta, f"estrella_{n:02d}.png"))
        n += 1
    print(f"estrellas: {n}")
    pygame.quit()


if __name__ == "__main__":
    main()
