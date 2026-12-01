"""
Animación de fondo del menú principal (como el "modo demostración" de los arcades).

Una mini partida sin sonido: Pac-Man se maneja solo (busca las bolitas más cercanas y
esquiva a los fantasmas) y los fantasmas lo persiguen con la misma IA arcade del juego.
Si come una bolita grande, persigue a los fantasmas asustados. Si lo atrapan, se ve su
animación de muerte y todo vuelve a empezar; si se come todas las bolitas, se rellenan.

Solo se actualiza mientras se ve el menú principal, así que no afecta a las partidas.
"""

import math
import random
from collections import deque
import pygame
from settings import *
from maze import Maze
from ghost import Ghost
from game import ClassicPlayer, FRIGHTENED_DURATION
import sprites

_DIRS = ((0, -1), (-1, 0), (0, 1), (1, 0))
OSCURECER   = 100    # 0 = sin capa oscura, 255 = negro: para que el menú se lea encima
PELIGRO     = 3       # casillas alrededor de un fantasma que Pac-Man evita
VEL_CAMARA  = 2.5     # qué tan rápido la cámara alcanza a Pac-Man


class FondoMenu:
    def __init__(self):
        self.maze   = Maze(num_players=2, map_index=0)     # mapa de 25×25
        self.spawn  = self.maze.player_spawns[0]
        self.pac    = ClassicPlayer(self.spawn, self.maze)
        self.ghosts = [Ghost(i, self.maze.ghost_spawns[i % len(self.maze.ghost_spawns)], self.maze)
                       for i in range(4)]
        self._dots_iniciales = [(c, r) for r in range(self.maze.rows) for c in range(self.maze.cols)
                                if self.maze.tile_at(c, r) == TILE_DOT]
        self.pellets_iniciales = self._colocar_pellets()
        self.pellets = list(self.pellets_iniciales)
        self.muerte  = None          # segundos desde que lo atraparon (animación)
        self._decidido_en = None     # casilla en la que ya se eligió dirección
        self._tam   = None           # tamaño de pantalla para el que está armado
        self._velo  = None           # capa oscura
        self._cam   = None           # cámara (float, para que se mueva suave)

    # ── Preparación ───────────────────────────────────────────────────────────

    def _colocar_pellets(self):
        """Una bolita grande cerca de cada esquina (como en el arcade)."""
        pellets = []
        pad = 2
        for c0, r0 in ((pad, pad), (self.maze.cols - 1 - pad, pad),
                       (pad, self.maze.rows - 1 - pad),
                       (self.maze.cols - 1 - pad, self.maze.rows - 1 - pad)):
            mejor = min(self._dots_iniciales, key=lambda d: abs(d[0] - c0) + abs(d[1] - r0))
            pellets.append(mejor)
        for c, r in pellets:
            self.maze.set_tile(c, r, TILE_FLOOR)
        return pellets

    def _ajustar_pantalla(self, W, H):
        """El mapa se agranda hasta cubrir toda la pantalla (sobra un poco arriba/abajo)."""
        if self._tam == (W, H):
            return
        self._tam = (W, H)
        ts = max(math.ceil(W / self.maze.cols), math.ceil(H / self.maze.rows))
        self.maze.tile_px      = ts
        self.maze._fondo_cache = None          # rehacer el mapa pre-dibujado a este tamaño
        self.maze._wall_cache  = None
        self._velo = pygame.Surface((W, H), pygame.SRCALPHA)
        self._velo.fill((0, 0, 0, OSCURECER))
        self._cam = None

    def _reiniciar_ronda(self):
        self.pac.respawn(self.spawn)
        self.pac.invincible = False
        self._decidido_en = None
        for g in self.ghosts:
            g._respawn()

    def _rellenar(self):
        for c, r in self._dots_iniciales:
            if (c, r) not in self.pellets_iniciales:
                self.maze.set_tile(c, r, TILE_DOT)
        self.pellets = list(self.pellets_iniciales)

    # ── "Piloto automático" de Pac-Man ────────────────────────────────────────

    def _libre(self, c, r):
        return self.maze.tile_at(c, r) not in (TILE_WALL, TILE_GHOST_DOOR)

    def _elegir_direccion(self):
        """Busca (BFS) el camino más corto a lo que le conviene sin pasar cerca de
        fantasmas peligrosos: un fantasma asustado cercano, una bolita grande si hay
        peligro, o la bolita más cercana. Si está acorralado, huye."""
        inicio = (self.pac.tile_x, self.pac.tile_y)
        peligrosos = [(g.tile_x, g.tile_y) for g in self.ghosts
                      if g.state not in (Ghost.STATE_FRIGHTENED, Ghost.STATE_EATEN)]
        asustados  = {(g.tile_x, g.tile_y) for g in self.ghosts if g.state == Ghost.STATE_FRIGHTENED}

        def peligro(c, r):
            return any(abs(c - gc) + abs(r - gr) <= PELIGRO for gc, gr in peligrosos)

        hay_peligro = any(abs(inicio[0] - gc) + abs(inicio[1] - gr) <= PELIGRO + 3
                          for gc, gr in peligrosos)
        pellets = set(self.pellets)

        primero = {inicio: None}
        cola    = deque([(inicio, 0)])
        while cola:
            (c, r), d = cola.popleft()
            if (c, r) != inicio:
                objetivo = ((c, r) in asustados and d <= 10) or \
                           ((c, r) in pellets and hay_peligro) or \
                           self.maze.tile_at(c, r) == TILE_DOT or (c, r) in pellets
                if objetivo:
                    return primero[(c, r)]
            for dx, dy in _DIRS:
                n = (c + dx, r + dy)
                if n in primero or not self._libre(*n) or peligro(*n):
                    continue
                primero[n] = primero[(c, r)] or (dx, dy)
                cola.append((n, d + 1))

        # Sin camino seguro: alejarse del fantasma más cercano
        mejor, mejor_dist = None, -1
        for dx, dy in _DIRS:
            n = (inicio[0] + dx, inicio[1] + dy)
            if not self._libre(*n):
                continue
            dist = min((abs(n[0] - gc) + abs(n[1] - gr) for gc, gr in peligrosos), default=99)
            if dist > mejor_dist or (dist == mejor_dist and random.random() < 0.5):
                mejor, mejor_dist = (dx, dy), dist
        return mejor

    # ── Actualizar ────────────────────────────────────────────────────────────

    def update(self, dt):
        dt = min(dt, 0.05)                      # tras un tirón, no dar un salto enorme
        if self.muerte is not None:
            self.muerte += dt
            if self.muerte > sprites.PAC_DEATH_FRAMES * sprites.PAC_DEATH_FRAME_TIME + 0.6:
                self.muerte = None
                self._reiniciar_ronda()
            return

        # Decide hacia dónde ir una vez por casilla (al llegar a una nueva)
        casilla = (self.pac.tile_x, self.pac.tile_y)
        if casilla != self._decidido_en:
            self._decidido_en = casilla
            d = self._elegir_direccion()
            if d:
                self.pac.set_direction(*d)

        self.pac.update(dt)
        for g in self.ghosts:
            g.update(dt, [self.pac], self.ghosts)

        c, r = self.pac.tile_x, self.pac.tile_y
        if self.maze.tile_at(c, r) == TILE_DOT:
            self.maze.set_tile(c, r, TILE_FLOOR)
        if (c, r) in self.pellets:
            self.pellets.remove((c, r))
            for g in self.ghosts:
                g.frighten(FRIGHTENED_DURATION)
        if not self.pellets and not any(self.maze.tile_at(dc, dr) == TILE_DOT
                                         for dc, dr in self._dots_iniciales):
            self._rellenar()

        if not self.pac.invincible:
            for g in self.ghosts:
                if math.hypot(self.pac.px - g.px, self.pac.py - g.py) < TILE_SIZE - 4:
                    if g.state == Ghost.STATE_FRIGHTENED:
                        g.get_eaten()
                    elif g.state != Ghost.STATE_EATEN:
                        self.muerte = 0.0       # lo atraparon
                        return

    # ── Dibujar ───────────────────────────────────────────────────────────────

    def draw(self, surface, dt):
        W, H = surface.get_size()
        self._ajustar_pantalla(W, H)
        ts    = self.maze.tile_px
        scale = ts / TILE_SIZE

        # Cámara que sigue suavemente a Pac-Man, sin salirse del mapa
        map_w, map_h = self.maze.cols * ts, self.maze.rows * ts
        obj = (self.pac.px * scale - W / 2, self.pac.py * scale - H / 2)
        if self._cam is None:
            self._cam = list(obj)
        k = 1 - math.exp(-VEL_CAMARA * min(dt, 0.1))
        self._cam[0] += (obj[0] - self._cam[0]) * k
        self._cam[1] += (obj[1] - self._cam[1]) * k
        cam_x = int(max(0, min(self._cam[0], map_w - W))) if map_w > W else -((W - map_w) // 2)
        cam_y = int(max(0, min(self._cam[1], map_h - H))) if map_h > H else -((H - map_h) // 2)

        surface.fill(DARK_BLUE)
        self.maze.draw(surface, cam_x, cam_y)

        if (pygame.time.get_ticks() // 250) % 2 == 0:      # bolitas grandes parpadeando
            for c, r in self.pellets:
                pygame.draw.circle(surface, DOT_COLOR,
                                   (c * ts + ts // 2 - cam_x, r * ts + ts // 2 - cam_y),
                                   max(3, round(ts * 0.4)))

        for g in self.ghosts:
            g.draw(surface, cam_x, cam_y, tile_px=ts)

        if self.muerte is not None:
            frame = int(self.muerte / sprites.PAC_DEATH_FRAME_TIME)
            if frame < sprites.PAC_DEATH_FRAMES:
                img = sprites.pacman_muerte(frame, max(4, ts - 2), YELLOW)
                if img:
                    surface.blit(img, img.get_rect(center=(int(self.pac.px * scale) - cam_x,
                                                           int(self.pac.py * scale) - cam_y)))
        else:
            self.pac.draw(surface, cam_x, cam_y, tile_px=ts)

        surface.blit(self._velo, (0, 0))      # capa oscura: el menú se lee encima
