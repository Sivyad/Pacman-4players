"""
Genera los sprites de fantasmas congelados a partir de "Fantasmas congelados.jpg"
y, si existe, de "Fantasmas_comidos_congelados.jpg" (asustados y congelados).

La hoja tiene 4 filas (rojo, rosa, celeste, naranja) y 8 columnas (derecha, izquierda,
arriba, abajo × 2 cuadros de patitas), igual que los fantasmas del arcade, con fondo
negro. Este script quita el fondo, separa los 32 cuadros y los ajusta para que el
cuerpo mida lo mismo que el fantasma normal:

    python tools/preparar_fantasmas_helados.py
"""

import os
import pygame

BASE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sprites")
ORIGINAL = os.path.join(BASE, "Fantasmas congelados.jpg")
ASUSTADOS = os.path.join(BASE, "Fantasmas_comidos_congelados.jpg")
DESTINO  = os.path.join(BASE, "fantasmas_helados")

DIRECCIONES  = ["right", "left", "up", "down"]
UMBRAL_FONDO = 45       # JPG: el fondo trae manchas de compresión, no es negro puro
ALTO_MINIMO  = 50       # filas más bajas son restos recortados, no fantasmas
# Lienzo de salida: el cuerpo mide 56 px de ancho (fantasma de 14 px × 4) con su
# centro en (32, 32); debajo sobra espacio para los carámbanos.
LIENZO, CUERPO, CENTRO = (64, 90), 56, 32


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


def cuadros(ruta):
    """Quita el fondo de una hoja y devuelve sus cuadros recortados, fila por fila."""
    hoja = pygame.image.load(ruta).convert()
    w, h = hoja.get_size()
    mask = pygame.mask.from_threshold(hoja, (0, 0, 0), (UMBRAL_FONDO,) * 3 + (255,))
    mask.invert()                                    # 1 = dibujo, 0 = fondo
    limpia = pygame.Surface((w, h), pygame.SRCALPHA)
    mask.to_surface(limpia, setsurface=hoja.convert_alpha(), unsetcolor=(0, 0, 0, 0))

    filas = [b for b in bandas([sum(mask.get_at((x, y)) for x in range(0, w, 2))
                                for y in range(h)])
             if b[1] - b[0] >= ALTO_MINIMO]
    resultado = []
    for y0, y1 in filas:
        fila = []
        for x0, x1 in bandas([sum(mask.get_at((x, y)) for y in range(y0, y1 + 1, 2))
                              for x in range(w)]):
            caja  = pygame.Rect(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
            parte = pygame.mask.Mask(caja.size)
            parte.draw(mask, (-caja.x, -caja.y))
            rects = parte.get_bounding_rects()
            fila.append(limpia.subsurface(rects[0].unionall(rects[1:]).move(caja.topleft)))
        resultado.append(fila)
    return resultado


def guardar(dibujo, nombre):
    """Ajusta el cuerpo al ancho del fantasma normal y lo guarda en el lienzo."""
    escala = CUERPO / dibujo.get_width()
    dw, dh = round(dibujo.get_width() * escala), round(dibujo.get_height() * escala)
    lienzo = pygame.Surface(LIENZO, pygame.SRCALPHA)
    lienzo.blit(pygame.transform.smoothscale(dibujo, (dw, dh)),
                (CENTRO - CUERPO // 2, CENTRO - CUERPO // 2))
    pygame.image.save(lienzo, os.path.join(DESTINO, nombre))


def main():
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    os.makedirs(DESTINO, exist_ok=True)

    for fantasma, fila in enumerate(cuadros(ORIGINAL)[:4]):
        for col, dibujo in enumerate(fila[:8]):
            guardar(dibujo, f"{fantasma}_{DIRECCIONES[col // 2]}_{col % 2}.png")
        print(f"fantasma {fantasma}: {len(fila[:8])} cuadros")

    # Asustados y congelados: columnas 0-1 azul, 2-3 blanco (fin del susto); 2 versiones por fila
    if os.path.exists(ASUSTADOS):
        for f, fila in enumerate(cuadros(ASUSTADOS)):
            for col, dibujo in enumerate(fila[:4]):
                guardar(dibujo, f"asustado_{f}_{col}.png")
        print("asustados congelados: listos")
    pygame.quit()


if __name__ == "__main__":
    main()
