import math
import random
import pygame
import time
from settings import *
import sprites


class Player:
    """
    Representa a un jugador en la partida multijugador.
    Maneja movimiento, escudos, inventario de bayas y estados especiales.
    """

    def __init__(self, player_id, spawn_tile, maze):
        self.id = player_id                         # 0-3
        self.color = PLAYER_COLORS[player_id]
        self.maze = maze

        # Posición en tiles y en píxeles
        self.tile_x, self.tile_y = spawn_tile
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2

        # Movimiento
        self.dx = 0
        self.dy = 0
        self.queued_dx = 0                          # siguiente dirección pedida
        self.queued_dy = 0
        self.speed = PLAYER_SPEED * TILE_SIZE       # px/segundo
        self.moving = False

        # Vida y escudos
        self.alive = True
        self.shields = MAX_SHIELDS
        self.invincible = False
        self.invincible_timer = 0.0

        # XP
        self.xp = 0

        # ── Inventario de bayas (máx 3 slots) ────────────────────────────────
        self.inventory = []                         # lista de BAYA_* strings
        self.item_cooldowns = {                     # tiempo restante de CD por slot
            0: 0.0, 1: 0.0, 2: 0.0
        }

        # ── Estados especiales ────────────────────────────────────────────────
        self.is_giant    = False
        self.giant_timer = 0.0

        self.is_invisible    = False
        self.invisible_timer = 0.0

        self.is_god    = False
        self.god_timer = 0.0

        self.is_frozen = False                      # afectado por baya de hielo ajena
        self.freeze_left = 0.0                      # segundos de hielo restantes (para el parpadeo)

        # ── Animación visual simple (sin sprites) ────────────────────────────
        self.facing = "right"                       # para dibujo de boca
        self.mouth_open = True
        self.mouth_timer = 0.0
        self.mouth_interval = 0.07                  # segundos por cuadro de la boca
        self.mouth_step  = 0                        # posición en PAC_MOUTH_CYCLE
        self.death_time  = None                     # segundos desde que murió (animación)
        self.sparkles    = []                       # estrellas del gigante: [x, y, edad, vida, índice]
        self._sparkle_timer = 0.0

        # ── Respawn temporal (parpadeo tras recibir daño) ─────────────────────
        self.blink_timer = 0.0
        self.visible = True                         # para parpadeo de invincibilidad

    # ── Propiedades derivadas ─────────────────────────────────────────────────

    @property
    def current_speed(self):
        if self.is_frozen:
            return 0.0
        return self.speed

    @property
    def radius(self):
        # Igual siendo gigante: el sprite se ve más grande, pero ocupa una sola casilla
        return TILE_SIZE // 2 - 2

    # ── Input (llamado desde el cliente/juego local) ──────────────────────────

    def set_direction(self, dx, dy):
        """Encola la siguiente dirección de movimiento."""
        self.queued_dx = dx
        self.queued_dy = dy

    def use_item(self, slot):
        """
        Intenta usar la baya en el slot indicado (0, 1 o 2).
        Retorna el tipo de baya usado o None si no hay/está en CD.
        """
        if self.is_giant:                # regla: siendo gigante no se usan bayas
            return None
        if slot >= len(self.inventory):
            return None
        if self.item_cooldowns[slot] > 0:
            return None

        baya = self.inventory.pop(slot)
        # Reordenar cooldowns al quitar item
        new_cd = {}
        for i in range(MAX_INVENTORY):
            new_cd[i] = self.item_cooldowns.get(i + (1 if i >= slot else 0), 0.0)
        self.item_cooldowns = new_cd
        self.item_cooldowns[len(self.inventory)] = ITEM_COOLDOWN

        self._apply_baya(baya)
        return baya

    def _apply_baya(self, baya):
        if baya == BAYA_ICE:
            pass                                    # el juego aplica el freeze global
        elif baya == BAYA_INVISIBLE:
            self.is_invisible    = True
            self.invisible_timer = BAYA_INVISIBLE_DURATION
        elif baya == BAYA_GOD:
            self.is_god    = True
            self.god_timer = BAYA_GOD_DURATION

    def pick_up_item(self, baya_type):
        """Añade una baya al inventario si hay espacio."""
        if len(self.inventory) < MAX_INVENTORY:
            self.inventory.append(baya_type)
            return True
        return False

    # ── Daño ─────────────────────────────────────────────────────────────────

    def take_damage(self, instant_kill=False):
        """
        Aplica daño al jugador.
        instant_kill=True: muerte inmediata (comido por gigante).
        Retorna True si el jugador murió.
        """
        if not self.alive:
            return False
        if self.invincible or self.is_god:
            return False

        if instant_kill:
            self.alive = False
            return True

        if self.shields > 0:
            self.shields -= 1
            self._start_invincibility()
            return False
        else:
            self.alive = False
            return True

    def _start_invincibility(self):
        self.invincible       = True
        self.invincible_timer = INVINCIBILITY_TIME
        self.blink_timer      = INVINCIBILITY_TIME

    def activate_giant(self):
        self.is_giant    = True
        self.giant_timer = GIANT_DURATION

    def apply_freeze(self):
        self.is_frozen = True

    def remove_freeze(self):
        self.is_frozen = False

    # ── Movimiento basado en tiles ────────────────────────────────────────────

    def _can_move(self, dx, dy):
        """Comprueba si el tile destino es transitable."""
        next_tx = self.tile_x + dx
        next_ty = self.tile_y + dy
        tile = self.maze.tile_at(next_tx, next_ty)
        return tile not in (TILE_WALL, TILE_GHOST_DOOR)

    def _snap_to_tile(self):
        """Ajusta posición exactamente al centro del tile actual."""
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2

    def update(self, dt):
        """Actualiza lógica del jugador. dt en segundos."""
        if not self.alive:
            return

        self._update_timers(dt)

        if self.is_frozen:
            return

        self._update_movement(dt)
        self._update_mouth(dt)

    def _update_timers(self, dt):
        # Invincibilidad
        if self.invincible:
            self.invincible_timer -= dt
            self.blink_timer      -= dt
            if self.invincible_timer <= 0:
                self.invincible       = False
                self.invincible_timer = 0.0
                self.visible          = True
            else:
                # Parpadea cada 0.15 s
                self.visible = (int(self.blink_timer / 0.15) % 2 == 0)

        # Gigante
        if self.is_giant:
            self.giant_timer -= dt
            if self.giant_timer <= 0:
                self.is_giant    = False
                self.giant_timer = 0.0

        # Invisible
        if self.is_invisible:
            self.invisible_timer -= dt
            if self.invisible_timer <= 0:
                self.is_invisible    = False
                self.invisible_timer = 0.0

        # God
        if self.is_god:
            self.god_timer -= dt
            if self.god_timer <= 0:
                self.is_god    = False
                self.god_timer = 0.0

        # Cooldowns de items
        for slot in list(self.item_cooldowns.keys()):
            if self.item_cooldowns[slot] > 0:
                self.item_cooldowns[slot] = max(0.0, self.item_cooldowns[slot] - dt)

    def _update_movement(self, dt):
        """
        Movimiento tile a tile.
        El jugador se mueve hacia el centro del siguiente tile y
        al llegar intenta aplicar la dirección encolada.
        """
        center_x = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        center_y = self.tile_y * TILE_SIZE + TILE_SIZE // 2

        # ¿Llegó al centro del tile actual?
        at_center = (abs(self.px - center_x) < 2 and abs(self.py - center_y) < 2)

        if at_center:
            self._snap_to_tile()

            # Intentar cambiar a dirección encolada
            if (self.queued_dx != 0 or self.queued_dy != 0):
                if self._can_move(self.queued_dx, self.queued_dy):
                    self.dx = self.queued_dx
                    self.dy = self.queued_dy

            # Si la dirección actual no es válida, detenerse
            if not self._can_move(self.dx, self.dy):
                self.dx = 0
                self.dy = 0

            if self.dx != 0 or self.dy != 0:
                self.tile_x += self.dx
                self.tile_y += self.dy

                # Actualizar facing
                if   self.dx ==  1: self.facing = "right"
                elif self.dx == -1: self.facing = "left"
                elif self.dy == -1: self.facing = "up"
                elif self.dy ==  1: self.facing = "down"

        # Mover en píxeles hacia el centro del tile destino
        target_x = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        target_y = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        move = self.current_speed * dt

        if abs(self.px - target_x) > 0:
            step = min(move, abs(self.px - target_x))
            self.px += step if target_x > self.px else -step

        if abs(self.py - target_y) > 0:
            step = min(move, abs(self.py - target_y))
            self.py += step if target_y > self.py else -step

    def animate(self, dt):
        """Animaciones visuales en el cliente (la lógica corre en el servidor)."""
        if self.death_time is not None:
            self.death_time += dt
        self._update_sparkles(dt)
        if not self.is_frozen:
            self._update_mouth(dt)
        if self.invincible:
            self.blink_timer += dt
            self.visible = (int(self.blink_timer / 0.15) % 2 == 0)
        else:
            self.blink_timer = 0.0
            self.visible     = True

    def _update_mouth(self, dt):
        self.mouth_timer += dt
        if self.mouth_timer >= self.mouth_interval:
            self.mouth_timer = 0.0
            self.mouth_step  = (self.mouth_step + 1) % len(sprites.PAC_MOUTH_CYCLE)
            self.mouth_open  = sprites.PAC_MOUTH_CYCLE[self.mouth_step] != sprites.PAC_CERRADA

    # ── Serialización para red ────────────────────────────────────────────────

    def to_dict(self):
        """Estado mínimo a enviar por red."""
        return {
            "id":           self.id,
            "px":           round(self.px, 1),     # 1 decimal sobra para dibujar
            "py":           round(self.py, 1),
            "tile_x":       self.tile_x,
            "tile_y":       self.tile_y,
            "facing":       self.facing,
            "alive":        self.alive,
            "shields":      self.shields,
            "xp":           self.xp,
            "inventory":    list(self.inventory),
            "is_giant":     self.is_giant,
            "giant_timer":  round(self.giant_timer, 2),
            "is_invisible": self.is_invisible,
            "invisible_timer": round(self.invisible_timer, 2),
            "is_god":       self.is_god,
            "god_timer":    round(self.god_timer, 2),
            "item_cooldowns": [round(self.item_cooldowns.get(i, 0.0), 2)
                               for i in range(MAX_INVENTORY)],
            "is_frozen":    self.is_frozen,
            "invincible":   self.invincible,
        }

    def from_dict(self, data):
        """Actualiza estado desde datos de red (clientes remotos)."""
        self.px           = data["px"]
        self.py           = data["py"]
        self.tile_x       = data["tile_x"]
        self.tile_y       = data["tile_y"]
        self.facing       = data["facing"]
        if self.alive and not data["alive"]:
            self.death_time = 0.0
        self.alive        = data["alive"]
        self.shields      = data["shields"]
        self.xp           = data["xp"]
        self.inventory    = data["inventory"]
        self.is_giant     = data["is_giant"]
        self.giant_timer  = data["giant_timer"]
        self.is_invisible = data["is_invisible"]
        self.invisible_timer = data.get("invisible_timer", 0.0)
        self.is_god       = data["is_god"]
        self.god_timer    = data.get("god_timer", 0.0)
        self.item_cooldowns = dict(enumerate(data.get("item_cooldowns", [])))
        self.is_frozen    = data["is_frozen"]
        self.invincible   = data["invincible"]

    # ── Renderizado ───────────────────────────────────────────────────────────

    def _update_sparkles(self, dt):
        """Estrellas que brotan alrededor del gigante y se quedan donde aparecen (estela)."""
        for s in self.sparkles:
            s[2] += dt
        self.sparkles = [s for s in self.sparkles if s[2] < s[3]]
        if not (self.is_giant and self.alive):
            return
        self._sparkle_timer -= dt
        while self._sparkle_timer <= 0:
            self._sparkle_timer += SPARKLE_EVERY
            ang  = random.uniform(0, 2 * math.pi)
            dist = TILE_SIZE * GIANT_DRAW_SCALE * random.uniform(0.45, 0.85)
            self.sparkles.append([self.px + math.cos(ang) * dist,
                                  self.py + math.sin(ang) * dist,
                                  0.0, random.uniform(0.45, 0.8),
                                  random.randrange(max(1, sprites.cantidad_estrellas()))])

    def _draw_sparkles(self, surface, camera_x, camera_y, tile_px):
        scale = tile_px / TILE_SIZE
        base  = tile_px * 0.55
        for sx, sy, edad, vida, idx in self.sparkles:
            # Crece y se encoge: brillo que aparece y se apaga
            size = round(base * math.sin(math.pi * edad / vida))
            img  = sprites.estrella(idx, size)
            if img:
                surface.blit(img, img.get_rect(center=(int(sx * scale) - camera_x,
                                                       int(sy * scale) - camera_y)))

    def _draw_god_wings(self, surface, x, y, size):
        """Alas a los lados del cuerpo (se dibujan antes, quedan detrás), aleteando."""
        ancho = max(2, round(size * 0.45))
        aleteo = round(math.sin(pygame.time.get_ticks() / 130) * size * 0.06)
        izq = sprites.god_pieza("ala_izq", ancho)
        der = sprites.god_pieza("ala_der", ancho)
        if izq and der:
            cy = y - round(size * 0.12) + aleteo
            surface.blit(izq, izq.get_rect(midright=(x - round(size * 0.28), cy)))
            surface.blit(der, der.get_rect(midleft=(x + round(size * 0.28), cy)))

    def _draw_god_halo(self, surface, x, y, size):
        """Aureola sobre la cabeza; devuelve el borde superior para subir el marcador."""
        halo = sprites.god_pieza("aureola", max(2, round(size * 0.8)))
        if not halo:
            return y - size // 2
        rect = halo.get_rect(midbottom=(x, y - size // 2 + round(size * 0.08)))
        surface.blit(halo, rect)
        return rect.top

    def _draw_death(self, surface, x, y, tile_px):
        if self.death_time is None:
            return
        frame = int(self.death_time / sprites.PAC_DEATH_FRAME_TIME)
        if frame >= sprites.PAC_DEATH_FRAMES:
            return
        img = sprites.pacman_muerte(frame, max(4, tile_px - 2), self.color)
        if img:
            surface.blit(img, img.get_rect(center=(x, y)))

    def draw(self, surface, camera_x=0, camera_y=0, is_local=True, tile_px=None):
        """
        Dibuja el jugador como círculo con boca (Pacman style).
        is_local: si es False y es invisible, no se dibuja.
        tile_px: tamaño de tile en píxeles para render (escala desde TILE_SIZE coords).
        """
        if tile_px is None:
            tile_px = TILE_SIZE
        scale = tile_px / TILE_SIZE
        x = int(self.px * scale) - camera_x
        y = int(self.py * scale) - camera_y
        r = max(1, tile_px // 2 - 2)

        if not self.alive:
            self._draw_death(surface, x, y, tile_px)
            return
        if not self.visible:
            return
        if self.is_invisible and not is_local:
            return

        # Estrellas del gigante detrás de Pac-Man
        self._draw_sparkles(surface, camera_x, camera_y, tile_px)

        # Color base con tinte según estado
        color = self.color
        if self.is_invisible and is_local:
            color = tuple(c // 2 for c in self.color)   # semitransparente visual

        frame = sprites.PAC_MOUTH_CYCLE[self.mouth_step]
        size  = max(4, tile_px - 2)
        if self.is_giant:
            size = round(size * GIANT_DRAW_SCALE)
            r    = size // 2 - 1
        # Congelado: sprite de hielo; al final del congelamiento alterna con el normal
        thawing = (self.freeze_left < FREEZE_BLINK_TIME
                   and int(self.freeze_left * 8) % 2 == 0)
        # Gigante: sprite arcoíris; al acabarse el efecto alterna con el normal
        shrinking = (self.giant_timer < GIANT_BLINK_TIME
                     and int(self.giant_timer * 8) % 2 == 0)
        helado, off = (sprites.pacman_helado(self.facing, frame, size)
                       if self.is_frozen and not thawing else (None, 0))
        gigante = (sprites.pacman_gigante(self.facing, frame, size)
                   if self.is_giant and not helado and not shrinking else None)
        # God: alas detrás y aureola encima; al acabarse el efecto alterna con el normal
        god_ending = (self.god_timer < GOD_BLINK_TIME
                      and int(self.god_timer * 8) % 2 == 0)
        god_look = self.is_god and not helado and not god_ending
        if god_look:
            self._draw_god_wings(surface, x, y, size)
        img = None if (helado or gigante) else sprites.pacman(self.facing, frame, size, color)
        if helado:
            surface.blit(helado, (x - off, y - off))
        elif gigante:
            surface.blit(gigante, gigante.get_rect(center=(x, y)))
        elif img:
            surface.blit(img, img.get_rect(center=(x, y)))
        elif self.mouth_open:
            angle_map = {
                "right": (30, 330),
                "left":  (210, 150),
                "up":    (120, 60),
                "down":  (300, 240),
            }
            start_a, end_a = angle_map.get(self.facing, (30, 330))
            import math
            points = [(x, y)]
            steps = 20
            start_r = math.radians(start_a)
            end_r   = math.radians(end_a)
            if end_r < start_r:
                end_r += 2 * math.pi
            for i in range(steps + 1):
                angle = start_r + (end_r - start_r) * i / steps
                points.append((x + r * math.cos(angle),
                                y - r * math.sin(angle)))
            pygame.draw.polygon(surface, color, points)
        else:
            pygame.draw.circle(surface, color, (x, y), r)

        head_top = y - r
        if god_look:
            head_top = self._draw_god_halo(surface, x, y, size)

        # Marcador 1P…P4 encima, con la flecha apuntando al jugador. Si no cabe bajo la
        # barra superior del HUD (36 px) se oculta, para no taparlo. Si es invisible,
        # no se llega aquí en pantallas ajenas.
        mark = sprites.marcador(self.id, round(tile_px * 1.15))
        if mark:
            top = head_top - 3 - mark.get_height()
            if top >= 37:
                surface.blit(mark, (x - mark.get_width() // 2, top))
        else:
            label = sprites.fuente(12).render(f"P{self.id + 1}", True, WHITE)
            surface.blit(label, (x - label.get_width() // 2, max(38, y - r - 16)))
