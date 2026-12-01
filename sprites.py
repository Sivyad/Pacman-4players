"""Carga de sprites con caché por tamaño (se cargan solo al dibujar, nunca en el servidor)."""

import os
import pygame
from settings import (BAYA_ICE, BAYA_INVISIBLE, BAYA_GOD,
                      PAC_DEATH_FRAMES, PAC_DEATH_FRAME_TIME)

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sprites", "bayas")

BAYA_GIGANTE = "gigante"
_ARCHIVOS = {
    BAYA_ICE:       "hielo.png",
    BAYA_INVISIBLE: "invisible.png",
    BAYA_GOD:       "god.png",
    BAYA_GIGANTE:   "gigante.png",
}

_originales = {}
_escalados  = {}

# ── Pac-Man (hoja del arcade) ─────────────────────────────────────────────────
_HOJA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sprites",
                     "Arcade - Pac-Man - Miscellaneous - General Sprites.png")
_PAC_X0 = 456                      # columna donde empiezan los personajes (cuadros de 16 px)
# fila de la hoja y esquina del dibujo de 13×13 dentro del cuadro (izq. y arriba van 1 px corridos)
_PAC_FILAS = {"right": (0, 1, 1), "left": (1, 2, 1), "up": (2, 1, 2), "down": (3, 1, 1)}
PAC_ABIERTA, PAC_MEDIA, PAC_CERRADA = 0, 1, 2
PAC_MOUTH_CYCLE = (PAC_CERRADA, PAC_MEDIA, PAC_ABIERTA, PAC_MEDIA)   # como en el arcade
_PAC_AMARILLO = (255, 255, 0)

_hoja      = None
_pacmans   = {}


def _cargar_hoja():
    global _hoja
    if _hoja is None:
        _hoja = pygame.image.load(_HOJA).convert() if os.path.exists(_HOJA) else False
    return _hoja


def pacman(facing, frame, size, color):
    """Pac-Man mirando a `facing`, cuadro 0/1/2 (abierta/media/cerrada), pintado de `color`."""
    key = (facing, frame, size, tuple(color))
    if key not in _pacmans:
        if not _cargar_hoja():
            _pacmans[key] = None
            return None
        fila, ox, oy = _PAC_FILAS.get(facing, _PAC_FILAS["right"])
        cuadro = _hoja.subsurface((_PAC_X0 + frame * 16 + ox, fila * 16 + oy, 13, 13))
        mask   = pygame.mask.from_threshold(cuadro, _PAC_AMARILLO, (1, 1, 1, 255))
        pintado = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        _pacmans[key] = pygame.transform.scale(pintado, (size, size))   # sin suavizar: pixel art
    return _pacmans[key]


# ── Números del arcade (copiados de los puntajes de la hoja: 200…1600, 100…5000) ─
# 7 píxeles de alto; el 9 no está en la hoja y es el 6 girado 180°, como en el arcade.
_DIGITOS = {
    "0": [".##.", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    "1": [".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"],
    "2": [".###.", "#...#", "#...#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###", "#...", "#...", "####", "#..#", "#..#", ".##."],
    "7": ["#####", "#...#", "...#.", "...#.", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
}
_DIGITOS["9"] = [fila[::-1] for fila in reversed(_DIGITOS["6"])]
_DIGITO_ALTO  = 7
_numeros      = {}


def numero(valor, escala, color):
    """Número dibujado con los dígitos del arcade; escala = píxeles de pantalla por píxel."""
    texto = str(valor)
    key = (texto, escala, tuple(color))
    if key not in _numeros:
        glifos = [_DIGITOS[d] for d in texto if d in _DIGITOS]
        ancho  = sum(len(g[0]) for g in glifos) + max(0, len(glifos) - 1)   # 1 px entre dígitos
        img = pygame.Surface((max(1, ancho) * escala, _DIGITO_ALTO * escala), pygame.SRCALPHA)
        x = 0
        for g in glifos:
            for fy, fila in enumerate(g):
                for fx, px in enumerate(fila):
                    if px == "#":
                        img.fill(color, ((x + fx) * escala, fy * escala, escala, escala))
            x += len(g[0]) + 1
        _numeros[key] = img
    return _numeros[key]


def texto_con_numero(font, antes, valor, despues, color, escala):
    """Superficie con texto normal + número del arcade + texto normal, centrados en vertical."""
    partes = [font.render(antes, True, color) if antes else None,
              numero(valor, escala, color),
              font.render(despues, True, color) if despues else None]
    partes = [p for p in partes if p is not None]
    sep    = escala * 3
    alto   = max(p.get_height() for p in partes)
    img    = pygame.Surface((sum(p.get_width() for p in partes) + sep * (len(partes) - 1), alto),
                            pygame.SRCALPHA)
    x = 0
    for p in partes:
        img.blit(p, (x, (alto - p.get_height()) // 2))
        x += p.get_width() + sep
    return img


# ── Fuente estilo arcade (generada por tools/generar_fuente_pacman.py) ───────
_FUENTE_PNG   = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "assets", "sprites", "fuente_pacman.png")
_FUENTE_TXT   = _FUENTE_PNG[:-4] + ".txt"
_FUENTE_CELDA = (8, 10)
_fuente       = None        # {carácter: superficie blanca recortada a su ancho}
_textos       = {}


def _cargar_fuente():
    global _fuente
    if _fuente is None:
        _fuente = {}
        if os.path.exists(_FUENTE_PNG) and os.path.exists(_FUENTE_TXT):
            hoja = pygame.image.load(_FUENTE_PNG).convert_alpha()
            with open(_FUENTE_TXT, encoding="utf-8") as f:
                orden = f.read()
            cw, ch = _FUENTE_CELDA
            por_fila = hoja.get_width() // cw
            for i, c in enumerate(orden):
                celda = hoja.subsurface(((i % por_fila) * cw, (i // por_fila) * ch, cw, ch))
                cols = [x for x in range(cw) if any(celda.get_at((x, y)).a for y in range(ch))]
                if c == " " or not cols:
                    _fuente[c] = pygame.Surface((3, ch), pygame.SRCALPHA)
                else:
                    _fuente[c] = celda.subsurface((cols[0], 0, cols[-1] - cols[0] + 1, ch)).copy()
    return _fuente


_TEXTO_ALTO = _FUENTE_CELDA[1] + 2   # +2 filas abajo: así la letra queda centrada (arriba van las tildes)


def texto_pacman(texto, escala, color):
    """Texto con la fuente del arcade (solo mayúsculas); None si falta la fuente."""
    key = (texto, escala, tuple(color))
    if key not in _textos:
        fuente = _cargar_fuente()
        glifos = [fuente.get(c) or fuente.get("?") for c in texto.upper()]
        glifos = [g for g in glifos if g is not None]
        if not glifos:
            _textos[key] = None
            return None
        ancho = sum(g.get_width() for g in glifos) + len(glifos) - 1     # 1 px entre letras
        img = pygame.Surface((ancho, _TEXTO_ALTO), pygame.SRCALPHA)
        x = 0
        for g in glifos:
            img.blit(g, (x, 0))
            x += g.get_width() + 1
        img.fill((*color[:3], 255), special_flags=pygame.BLEND_RGBA_MULT)   # blanco → color
        _textos[key] = pygame.transform.scale(img, (ancho * escala, _TEXTO_ALTO * escala))
    return _textos[key]


class FuenteArcade:
    """Se usa como una fuente de pygame (render, size), pero dibuja con la fuente del arcade."""

    def __init__(self, size):
        # Escala entera para que los píxeles sigan nítidos (~11 puntos por píxel de letra)
        self.escala = max(1, round(size / 11))

    def render(self, texto, antialias=True, color=(255, 255, 255), background=None):
        img = texto_pacman(texto, self.escala, color) if texto else None
        if img is None:
            img = pygame.Surface((1, self.get_height()), pygame.SRCALPHA)
        return img

    def size(self, texto):
        return self.render(texto).get_size()

    def get_height(self):
        return _TEXTO_ALTO * self.escala

    get_linesize = get_height


def _aclarar(color, cuanto):
    return tuple(min(255, c + cuanto) for c in color[:3])


def _oscurecer(color, factor):
    return tuple(int(c * factor) for c in color[:3])


def _escalonada(surface, color, x, y, w, h, p):
    """Rectángulo con las 4 esquinas recortadas en escalón de un "píxel" (p)."""
    pygame.draw.rect(surface, color, (x + p, y, w - 2 * p, h))
    pygame.draw.rect(surface, color, (x, y + p, w, h - 2 * p))


def caja_pixel(surface, rect, relleno, p=4, hundida=False, borde=None):
    """Caja estilo pixel art (como los botones de NES): contorno exterior claro, línea
    oscura por dentro y relleno con relieve (claro arriba-izquierda, oscuro abajo-derecha).
    Todas las esquinas van recortadas en escalón. hundida=True invierte el relieve
    (campos de texto, barras). `p` es el tamaño de cada "píxel" del dibujo."""
    x, y, w, h = rect
    if borde is None:
        borde = _aclarar(relleno, 140)                 # contorno claro del mismo tono
    _escalonada(surface, borde, x, y, w, h, p)                              # contorno
    _escalonada(surface, (8, 8, 20), x + p, y + p, w - 2 * p, h - 2 * p, p)  # línea oscura
    fx, fy, fw, fh = x + 2 * p, y + 2 * p, w - 4 * p, h - 4 * p
    pygame.draw.rect(surface, relleno, (fx, fy, fw, fh))                    # relleno
    # Relieve
    claro, oscuro = _aclarar(relleno, 70), _oscurecer(relleno, 0.55)
    luz, sombra = (oscuro, claro) if hundida else (claro, oscuro)
    pygame.draw.rect(surface, luz,    (fx, fy, fw, p))               # arriba
    pygame.draw.rect(surface, luz,    (fx, fy, p, fh))               # izquierda
    pygame.draw.rect(surface, sombra, (fx, fy + fh - p, fw, p))      # abajo
    pygame.draw.rect(surface, sombra, (fx + fw - p, fy, p, fh))      # derecha


def texto_con_borde(fuente_, texto, color, grosor=3, color_borde=(0, 0, 0)):
    """Texto con contorno (por defecto negro) de `grosor` píxeles alrededor de cada letra,
    para que se lea encima del mapa. El borde es cuadrado, como los píxeles de la fuente."""
    letras = fuente_.render(texto, True, color)
    borde  = fuente_.render(texto, True, color_borde)
    w, h   = letras.get_size()
    img    = pygame.Surface((w + grosor * 2, h + grosor * 2), pygame.SRCALPHA)
    for dx in range(-grosor, grosor + 1):
        for dy in range(-grosor, grosor + 1):
            if dx or dy:
                img.blit(borde, (grosor + dx, grosor + dy))
    img.blit(letras, (grosor, grosor))
    return img


_ready_go_cache = {}


def dibujar_ready_go(surface, transcurrido):
    """Texto grande del inicio: "READY!" (amarillo) y, desde READY_GO_GO_EN segundos,
    "GO!" (verde) que aparece de golpe más grande y se asienta. `transcurrido` = segundos
    desde que empezó el sonido. Se usa en solitario y en multijugador."""
    from settings import READY_GO_GO_EN
    if not _ready_go_cache:
        _ready_go_cache["ready"] = texto_con_borde(fuente(72), "READY!", (255, 220, 0), 6)
        _ready_go_cache["go"]    = texto_con_borde(fuente(96), "GO!", (60, 230, 90), 7)
    W, H = surface.get_size()
    if transcurrido < READY_GO_GO_EN:
        img = _ready_go_cache["ready"]
        # parpadeo suave como en el arcade (visible casi siempre)
        if int(transcurrido * 4) % 4 == 3:
            return
    else:
        img = _ready_go_cache["go"]
        t = transcurrido - READY_GO_GO_EN
        escala = 1.0 + max(0.0, 0.18 - t) * 3          # "golpe": empieza a 1.54× y baja a 1×
        if escala > 1.0:
            img = pygame.transform.scale(img, (int(img.get_width() * escala),
                                               int(img.get_height() * escala)))
    surface.blit(img, (W // 2 - img.get_width() // 2, H // 2 - img.get_height() // 2))


_fuentes = {}


def fuente(size):
    """Fuente del arcade del tamaño equivalente a `size` puntos."""
    if size not in _fuentes:
        _fuentes[size] = FuenteArcade(size)
    return _fuentes[size]


# ── Pac-Man congelado (generado por tools/preparar_pacman_helado.py) ─────────
_HELADO_DIR     = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "assets", "sprites", "pacman_helado")
_HELADO_CIRCULO = 52        # diámetro del círculo de Pac-Man dentro del lienzo
_HELADO_CENTRO  = 32        # centro de Pac-Man dentro del lienzo (x e y)
_helados_orig   = {}
_helados        = {}


def pacman_helado(facing, frame, pac_size):
    """(imagen, desplazamiento) de Pac-Man congelado; desplazamiento = centro dentro de la imagen."""
    key = (facing, frame, pac_size)
    if key not in _helados:
        nombre = f"{facing}_{frame}"
        if nombre not in _helados_orig:
            path = os.path.join(_HELADO_DIR, nombre + ".png")
            _helados_orig[nombre] = (pygame.image.load(path).convert_alpha()
                                     if os.path.exists(path) else None)
        img = _helados_orig[nombre]
        if img is None:
            _helados[key] = (None, 0)
        else:
            escala = pac_size / _HELADO_CIRCULO
            w, h = round(img.get_width() * escala), round(img.get_height() * escala)
            _helados[key] = (pygame.transform.smoothscale(img, (w, h)),
                             round(_HELADO_CENTRO * escala))
    return _helados[key]


# ── Fantasmas congelados (generados por tools/preparar_fantasmas_helados.py) ──
_FHELADO_DIR    = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "assets", "sprites", "fantasmas_helados")
_FHELADO_CUERPO = 56        # ancho del cuerpo del fantasma dentro del lienzo
_FHELADO_CENTRO = 32        # centro del fantasma dentro del lienzo (x e y)
_fhelados_orig  = {}
_fhelados       = {}


def fantasma_helado(ghost_id, facing, frame, ghost_size):
    """(imagen, desplazamiento) del fantasma congelado; desplazamiento = centro dentro de la imagen."""
    return _fantasma_helado(f"{ghost_id % 4}_{facing}_{frame}", ghost_size)


def fantasma_helado_asustado(blanco, ghost_size):
    """Fantasma asustado y congelado: azul, o blanco si se le acaba el susto."""
    return _fantasma_helado("asustado_0_2" if blanco else "asustado_0_0", ghost_size)


def _fantasma_helado(nombre, ghost_size):
    key = (nombre, ghost_size)
    if key not in _fhelados:
        if nombre not in _fhelados_orig:
            path = os.path.join(_FHELADO_DIR, nombre + ".png")
            _fhelados_orig[nombre] = (pygame.image.load(path).convert_alpha()
                                      if os.path.exists(path) else None)
        img = _fhelados_orig[nombre]
        if img is None:
            _fhelados[key] = (None, 0)
        else:
            escala = ghost_size / _FHELADO_CUERPO
            w, h = round(img.get_width() * escala), round(img.get_height() * escala)
            _fhelados[key] = (pygame.transform.smoothscale(img, (w, h)),
                              round(_FHELADO_CENTRO * escala))
    return _fhelados[key]


# ── Marcadores de jugador 1P…P4 (generados por tools/preparar_marcadores.py) ──
_MARCADOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "assets", "sprites", "marcadores")
_marcadores_orig = {}
_marcadores      = {}


def marcador(player_id, alto):
    """Marcador con flecha que va encima del jugador, escalado a `alto` píxeles."""
    key = (player_id % 4, alto)
    if key not in _marcadores:
        n = player_id % 4 + 1
        if n not in _marcadores_orig:
            path = os.path.join(_MARCADOR_DIR, f"p{n}.png")
            _marcadores_orig[n] = (pygame.image.load(path).convert_alpha()
                                   if os.path.exists(path) else None)
        img = _marcadores_orig[n]
        _marcadores[key] = (None if img is None else pygame.transform.smoothscale(
            img, (max(1, round(img.get_width() * alto / img.get_height())), alto)))
    return _marcadores[key]


# ── Pac-Man con la baya gigante (generado por tools/preparar_pacman_gigante.py) ─
_GIGANTE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "assets", "sprites", "pacman_gigante")
_gigantes_orig = {}
_gigantes      = {}


def pacman_gigante(facing, frame, pac_size):
    """Pac-Man arcoíris; el lienzo de 64 px tiene el círculo de 52 px centrado."""
    key = (facing, frame, pac_size)
    if key not in _gigantes:
        nombre = f"{facing}_{frame}"
        if nombre not in _gigantes_orig:
            path = os.path.join(_GIGANTE_DIR, nombre + ".png")
            _gigantes_orig[nombre] = (pygame.image.load(path).convert_alpha()
                                      if os.path.exists(path) else None)
        img = _gigantes_orig[nombre]
        lado = round(64 * pac_size / 52)
        _gigantes[key] = None if img is None else pygame.transform.smoothscale(img, (lado, lado))
    return _gigantes[key]


# ── Aureola y alas del Pac-Man god (generadas por tools/preparar_pacman_god.py) ─
_GOD_DIR    = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "assets", "sprites", "pacman_god")
_god_orig   = {}
_god        = {}


def god_pieza(nombre, ancho):
    """'aureola', 'ala_izq' o 'ala_der' escalada a `ancho` px (pixel art, sin suavizar)."""
    key = (nombre, ancho)
    if key not in _god:
        if nombre not in _god_orig:
            path = os.path.join(_GOD_DIR, nombre + ".png")
            _god_orig[nombre] = (pygame.image.load(path).convert_alpha()
                                 if os.path.exists(path) else None)
        img = _god_orig[nombre]
        _god[key] = (None if img is None or ancho < 2 else pygame.transform.scale(
            img, (ancho, max(1, round(img.get_height() * ancho / img.get_width())))))
    return _god[key]


_ESTRELLAS_DIR = os.path.join(_GIGANTE_DIR, "estrellas")
_estrellas_orig = None
_estrellas      = {}


def cantidad_estrellas():
    global _estrellas_orig
    if _estrellas_orig is None:
        _estrellas_orig = ([pygame.image.load(os.path.join(_ESTRELLAS_DIR, f)).convert_alpha()
                            for f in sorted(os.listdir(_ESTRELLAS_DIR)) if f.endswith(".png")]
                           if os.path.isdir(_ESTRELLAS_DIR) else [])
    return len(_estrellas_orig)


def estrella(indice, size):
    """Estrella del brillo del Pac-Man gigante, escalada a size×size (o None)."""
    if not cantidad_estrellas() or size < 2:
        return None
    key = (indice % len(_estrellas_orig), size)
    if key not in _estrellas:
        _estrellas[key] = pygame.transform.smoothscale(_estrellas_orig[key[0]], (size, size))
    return _estrellas[key]


# ── Muerte de Pac-Man: fila 0, columnas 3..13 de la hoja ─────────────────────
_muertes = {}


def pacman_muerte(frame, pac_size, color):
    """Cuadro de la animación de muerte, a la misma escala que un Pac-Man de `pac_size`."""
    key = (frame, pac_size, tuple(color))
    if key not in _muertes:
        if not _cargar_hoja():
            _muertes[key] = None
            return None
        cuadro  = _hoja.subsurface((_PAC_X0 + (3 + frame) * 16, 0, 16, 16))
        mask    = pygame.mask.from_threshold(cuadro, _PAC_AMARILLO, (1, 1, 1, 255))
        pintado = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        size    = round(pac_size * 16 / 13)          # el cuadro entero mide 16, Pac-Man 13
        _muertes[key] = pygame.transform.scale(pintado, (size, size))
    return _muertes[key]


# ── Fantasmas: filas 4..7 (rojo, rosa, celeste, naranja), cuadros de 14×14 ───
_GHOST_DIR_COL = {"right": 0, "left": 2, "up": 4, "down": 6}     # + 0/1 para las patitas
_EYES_COL      = {"right": 8, "left": 9, "up": 10, "down": 11}   # fila 5
GHOST_NORMAL, GHOST_SCARED, GHOST_SCARED_END, GHOST_EYES = "normal", "asustado", "blanco", "ojos"
_FROZEN_TINT   = (150, 220, 255)
_fantasmas = {}


def fantasma(kind, ghost_id, facing, frame, size, frozen=False):
    """Sprite de fantasma. kind: GHOST_NORMAL / GHOST_SCARED / GHOST_SCARED_END / GHOST_EYES."""
    key = (kind, ghost_id % 4, facing, frame, size, frozen)
    if key not in _fantasmas:
        if not _cargar_hoja():
            _fantasmas[key] = None
            return None
        if kind == GHOST_NORMAL:
            fila, col = 4 + ghost_id % 4, _GHOST_DIR_COL.get(facing, 2) + frame
        elif kind == GHOST_SCARED:
            fila, col = 4, 8 + frame
        elif kind == GHOST_SCARED_END:
            fila, col = 4, 10 + frame
        else:
            fila, col = 5, _EYES_COL.get(facing, 9)
        cuadro = _hoja.subsurface((_PAC_X0 + col * 16 + 1, fila * 16 + 1, 14, 14))
        img = pygame.Surface((14, 14), pygame.SRCALPHA)
        img.blit(cuadro, (0, 0))
        fondo = pygame.mask.from_threshold(cuadro, (0, 0, 0), (1, 1, 1, 255))
        fondo.to_surface(img, setcolor=(0, 0, 0, 0), unsetcolor=None)   # fondo negro → transparente
        if frozen:
            hielo = fondo.copy()
            hielo.invert()
            img.blit(hielo.to_surface(setcolor=(*_FROZEN_TINT, 170), unsetcolor=(0, 0, 0, 0)), (0, 0))
        _fantasmas[key] = pygame.transform.scale(img, (size, size))
    return _fantasmas[key]


def baya(tipo, size):
    """Sprite de la baya escalado a size×size, o None si falta el archivo."""
    key = (tipo, size)
    if key not in _escalados:
        if tipo not in _originales:
            path = os.path.join(_DIR, _ARCHIVOS[tipo])
            _originales[tipo] = (pygame.image.load(path).convert_alpha()
                                 if os.path.exists(path) else None)
        img = _originales[tipo]
        _escalados[key] = (pygame.transform.smoothscale(img, (size, size))
                           if img is not None else None)
    return _escalados[key]
