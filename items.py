import pygame
import random
import math
from settings import *
import sprites


class GiantBerry:
    """
    Baya gigante: aparece en el mapa, al comerla el jugador se vuelve gigante
    por GIANT_DURATION segundos. Reaparece GIANT_RESPAWN segundos después.
    Solo existe una en el mapa a la vez.
    """

    def __init__(self, maze):
        self.maze            = maze
        self.pos             = maze.giant_berry_pos   # (tile_x, tile_y) o None
        self.active          = True
        self.respawn_timer   = 0.0
        self.anim_timer      = 0.0                    # para pulso visual
        self._primera_pendiente = False               # aún no apareció por primera vez
        self.aparecio_primera   = False               # aviso para el servidor (una sola vez)

    def retrasar_primera_aparicion(self, segundos):
        """Al empezar la partida: la baya no está y aparece recién a los `segundos`,
        en su lugar de siempre. Las reapariciones siguientes usan GIANT_RESPAWN."""
        if segundos <= 0:
            return
        self.active             = False
        self.respawn_timer      = segundos
        self._primera_pendiente = True

    def collect(self):
        """Llamado cuando un jugador la recoge. Inicia cooldown de reaparición."""
        self.active        = False
        self.respawn_timer = GIANT_RESPAWN

    def update(self, dt):
        self.anim_timer += dt
        if not self.active:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0:
                if self._primera_pendiente:
                    # Primera aparición: en su lugar original (self.pos no cambió)
                    self._primera_pendiente = False
                    self.aparecio_primera   = True
                    self.active             = True
                    self.respawn_timer      = 0.0
                else:
                    self._respawn()

    def _respawn(self):
        """Reaparece en una posición FLOOR aleatoria del mapa."""
        free = [
            (c, r) for r in range(self.maze.rows)
            for c in range(self.maze.cols)
            if self.maze.tile_at(c, r) not in (TILE_WALL, TILE_GHOST_SPAWN, TILE_GHOST_DOOR)
        ]
        if free:
            self.pos    = random.choice(free)
        self.active        = True
        self.respawn_timer = 0.0

    def check_collision(self, player):
        """Retorna True si el jugador toca la baya gigante."""
        if not self.active or self.pos is None:
            return False
        bx = self.pos[0] * TILE_SIZE + TILE_SIZE // 2
        by = self.pos[1] * TILE_SIZE + TILE_SIZE // 2
        dist = math.hypot(player.px - bx, player.py - by)
        return dist < TILE_SIZE // 2 + player.radius - 4

    def draw(self, surface, camera_x=0, camera_y=0, tile_px=None):
        if not self.active or self.pos is None:
            return
        if tile_px is None:
            tile_px = TILE_SIZE
        bx = self.pos[0] * tile_px + tile_px // 2 - camera_x
        by = self.pos[1] * tile_px + tile_px // 2 - camera_y

        # Pulso visual
        pulse = int(max(1, tile_px // 8) * math.sin(self.anim_timer * 4))

        img = sprites.baya(sprites.BAYA_GIGANTE, int(tile_px * 1.25) + pulse)
        if img:
            surface.blit(img, img.get_rect(center=(bx, by)))
            return

        r = max(2, tile_px // 2 - 2 + pulse)
        pygame.draw.circle(surface, PURPLE, (bx, by), r)
        pygame.draw.circle(surface, WHITE,  (bx, by), r, 2)

        # Brillo interior
        pygame.draw.circle(surface, (200, 150, 255), (bx - r//4, by - r//4), r//3)

    def time_until_respawn(self):
        return max(0.0, self.respawn_timer)


# ─────────────────────────────────────────────────────────────────────────────

class ItemBox:
    """
    Baya recogible (hielo, invisible o god), elegida al azar.
    Al ser recogida, desaparece y reaparece con un item aleatorio tras
    ITEM_RESPAWN segundos.
    """

    def __init__(self, tile_pos, maze):
        self.maze = maze
        self.tile_x, self.tile_y = tile_pos
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2

        self.baya_type     = self._random_baya()
        self.active        = True
        self.respawn_timer = 0.0
        self.anim_timer    = 0.0

    def _random_baya(self):
        return random.choice([BAYA_ICE, BAYA_INVISIBLE, BAYA_GOD])

    def collect(self):
        """Llamado cuando un jugador recoge el item."""
        baya               = self.baya_type
        self.active        = False
        self.baya_type     = None
        self.respawn_timer = ITEM_RESPAWN
        return baya

    def _respawn(self):
        free = [
            (c, r) for r in range(self.maze.rows)
            for c in range(self.maze.cols)
            if self.maze.tile_at(c, r) not in (TILE_WALL, TILE_GHOST_SPAWN, TILE_GHOST_DOOR)
        ]
        if free:
            self.tile_x, self.tile_y = random.choice(free)
            self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
            self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        self.baya_type     = self._random_baya()
        self.active        = True
        self.respawn_timer = 0.0

    def update(self, dt):
        self.anim_timer += dt
        if not self.active:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0:
                self._respawn()

    def check_collision(self, player):
        if not self.active:
            return False
        dist = math.hypot(player.px - self.px, player.py - self.py)
        return dist < TILE_SIZE // 2 + player.radius - 4

    def draw(self, surface, camera_x=0, camera_y=0, tile_px=None):
        if not self.active or not self.baya_type:
            return
        if tile_px is None:
            tile_px = TILE_SIZE
        pad = max(2, tile_px // 8)
        x = self.tile_x * tile_px - camera_x
        y = self.tile_y * tile_px - camera_y

        # La baya flota sobre su casilla, sin caja
        img = sprites.baya(self.baya_type, tile_px)
        if img:
            bob = round(math.sin(self.anim_timer * 3) * max(1, tile_px // 12))
            surface.blit(img, (x, y + bob))
            return

        rect  = pygame.Rect(x + pad, y + pad, tile_px - pad * 2, tile_px - pad * 2)
        color = BAYA_COLORS[self.baya_type]
        pygame.draw.rect(surface, DARK_BLUE, rect)
        pygame.draw.rect(surface, color, rect, max(1, tile_px // 10))

        # Icono según tipo
        cx = x + tile_px // 2
        cy = y + tile_px // 2
        r  = max(2, tile_px // 2 - 8)

        if self.baya_type == BAYA_ICE:
            for angle in [0, 60, 120]:
                rad = math.radians(angle)
                x1 = cx + int(r * math.cos(rad))
                y1 = cy + int(r * math.sin(rad))
                x2 = cx - int(r * math.cos(rad))
                y2 = cy - int(r * math.sin(rad))
                pygame.draw.line(surface, ICE_BLUE, (x1, y1), (x2, y2), 2)

        elif self.baya_type == BAYA_INVISIBLE:
            for i in range(8):
                angle = math.radians(i * 45 + self.anim_timer * 60)
                px_   = cx + int(r * math.cos(angle))
                py_   = cy + int(r * math.sin(angle))
                pygame.draw.circle(surface, PURPLE, (px_, py_), 2)

        elif self.baya_type == BAYA_GOD:
            for i in range(5):
                angle = math.radians(i * 72 - 90)
                ex = cx + int(r * math.cos(angle))
                ey = cy + int(r * math.sin(angle))
                pygame.draw.line(surface, GOLD, (cx, cy), (ex, ey), 2)


# ─────────────────────────────────────────────────────────────────────────────

class ItemManager:
    """
    Gestiona todos los items del mapa:
    - 1 baya gigante
    - N cajas de items (bayas de inventario)
    Procesa colisiones y efectos globales (freeze, etc.)
    """

    def __init__(self, maze):
        self.maze         = maze
        self.giant_berry  = GiantBerry(maze)
        self.item_boxes   = [ItemBox(pos, maze) for pos in maze.item_boxes]
        self.giant_taken_by = None  # id del jugador que acaba de comer la baya gigante
        self.bayas_comidas_por = []  # ids de jugadores que acaban de comer una baya de inventario

        # Freeze global activo
        self.freeze_active = False
        self.freeze_timer  = 0.0

    # ── Update ────────────────────────────────────────────────────────────────

    def update(self, dt, players, ghosts):
        self.giant_berry.update(dt)
        for box in self.item_boxes:
            box.update(dt)

        # Freeze global
        if self.freeze_active:
            self.freeze_timer -= dt
            if self.freeze_timer <= 0:
                self._end_freeze(players, ghosts)

        self._check_collisions(players, ghosts)

    def _check_collisions(self, players, ghosts):
        for player in players:
            if not player.alive or player.is_frozen:
                continue

            # Baya gigante
            if self.giant_berry.check_collision(player):
                self.giant_berry.collect()
                player.activate_giant()
                self.giant_taken_by = player.id
                for g in ghosts:
                    g.frighten(GIANT_DURATION)

            # Cajas de items
            for box in self.item_boxes:
                if box.check_collision(player):
                    baya = box.collect()
                    if baya:
                        self.bayas_comidas_por.append(player.id)   # para el sonido de quien la comió
                        if not player.pick_up_item(baya):
                            # Inventario lleno: se pierde el item
                            box.active        = False
                            box.respawn_timer = ITEM_RESPAWN

    def activate_freeze(self, duration, source_player, players, ghosts):
        """
        Activa el freeze global. Congela a todos los jugadores (excepto
        source_player) y a todos los fantasmas.
        """
        self.freeze_active = True
        self.freeze_timer  = duration

        for p in players:
            if p.id != source_player.id and p.alive:
                p.apply_freeze()
        for g in ghosts:
            g.freeze(duration)

    def _end_freeze(self, players, ghosts):
        self.freeze_active = False
        self.freeze_timer  = 0.0
        for p in players:
            p.remove_freeze()
        for g in ghosts:
            if g.state == Ghost.STATE_FROZEN:
                g.unfreeze()

    # ── Renderizado ───────────────────────────────────────────────────────────

    def draw(self, surface, camera_x=0, camera_y=0, tile_px=None):
        self.giant_berry.draw(surface, camera_x, camera_y, tile_px=tile_px)
        for box in self.item_boxes:
            box.draw(surface, camera_x, camera_y, tile_px=tile_px)

        # Overlay de freeze global
        if self.freeze_active:
            overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            alpha   = int(40 * (self.freeze_timer / BAYA_ICE_DURATION))
            overlay.fill((160, 220, 255, max(0, alpha)))
            surface.blit(overlay, (0, 0))

    def giant_berry_respawn_time(self):
        return self.giant_berry.time_until_respawn()


# Importación diferida para evitar ciclo con ghost.py
from ghost import Ghost
