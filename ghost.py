import pygame
import random
import math
from collections import deque
from settings import *
import sprites

# Ciclo de modos scatter/chase (segundos): [(scatter, chase), ...]
# Última entrada tiene chase=None → chase indefinido
_MODE_SCHEDULE = [(7, 20), (7, 20), (5, 20), (5, None)]

# Distancia (en línea recta, en tiles) a la que Clyde deja de perseguir y huye a su esquina
_CLYDE_FLEE_DIST = 8

# Casillas que no sirven como objetivo de persecución (paredes y casa de fantasmas)
_NOT_TARGET = (TILE_WALL, TILE_GHOST_DOOR, TILE_GHOST_SPAWN)

# Orden de preferencia del arcade cuando dos direcciones empatan: arriba, izquierda, abajo, derecha
_DIRS_ARCADE = ((0, -1), (-1, 0), (0, 1), (1, 0))


class Ghost:
    """
    Fantasma con IA estilo Pacman clásico.
    Cada ID tiene personalidad distinta:
      0 Blinky (rojo)   – persecución directa
      1 Pinky  (rosa)   – apunta 4 tiles adelante del jugador
      2 Inky   (cian)   – flanqueo: usa posición de Blinky + jugador
      3 Clyde  (naranja)– persigue si lejos, huye a su esquina si cerca
    Modos globales: SCATTER → CHASE → SCATTER → … (ciclo)
    Estados especiales: FRIGHTENED (asustado), EATEN, FROZEN
    """

    STATE_CHASE      = "chase"
    STATE_SCATTER    = "scatter"
    STATE_FRIGHTENED = "frightened"
    STATE_EATEN      = "eaten"
    STATE_FROZEN     = "frozen"

    def __init__(self, ghost_id, spawn_tile, maze):
        self.id    = ghost_id
        self.color = GHOST_COLORS[ghost_id % len(GHOST_COLORS)]
        self.maze  = maze

        self.spawn_tile = spawn_tile
        self.tile_x, self.tile_y = spawn_tile
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2

        self.state        = Ghost.STATE_SCATTER
        self.speed        = GHOST_SPEED * TILE_SIZE        # px/s
        self.eaten_speed  = GHOST_SPEED * TILE_SIZE * 2.5  # más rápido al regresar

        # ── Ciclo scatter / chase ─────────────────────────────────────────
        self._mode_phase = 0                   # índice en _MODE_SCHEDULE
        self._mode_timer = _MODE_SCHEDULE[0][0]  # empieza en scatter
        self._in_scatter_phase = True          # True = actualmente scatter

        # Esquina de dispersión propia de este fantasma
        self.scatter_corner = self._calc_scatter_corner()

        # ── Pathfinding ───────────────────────────────────────────────────
        self.path          = []
        self.path_timer    = 0.0
        self.path_interval = 0.5     # recalcular cada 0.5 s

        # Dirección actual (para evitar giro de 180° y para Pinky/Inky)
        self.dir_x = 0
        self.dir_y = 0

        # ── Estados especiales ────────────────────────────────────────────
        self.frightened_timer  = 0.0
        self.frozen_timer      = 0.0
        self._pre_special_state = None   # estado guardado antes de freeze/fright

        # Media vuelta pendiente (al cambiar de modo o asustarse, como en el arcade)
        self._reverse_pending = False

        # Salida escalonada de la casa: cada fantasma espera su turno
        self.release_timer = GHOST_RELEASE_DELAYS[self.id % len(GHOST_RELEASE_DELAYS)]

        # Animación
        self.anim_timer = 0.0

    # ── Esquina de dispersión ─────────────────────────────────────────────────

    def _calc_scatter_corner(self):
        """Esquina propia según ID: 0=arriba-der, 1=arriba-izq, 2=abajo-der, 3=abajo-izq.
        Como en el arcade, el objetivo está FUERA del mapa: el fantasma nunca llega,
        así que da vueltas alrededor del bloque de su esquina en vez de quedarse quieto."""
        C, R = self.maze.cols, self.maze.rows
        corners = [
            (C + 1, -2),    # Blinky: arriba-derecha
            (-2, -2),       # Pinky:  arriba-izquierda
            (C + 1, R + 1), # Inky:   abajo-derecha
            (-2, R + 1),    # Clyde:  abajo-izquierda
        ]
        return corners[self.id % 4]

    def _nearest_floor(self, c, r):
        """Tile de suelo más cercano a (c, r), fuera de la casa de fantasmas."""
        if self.maze.tile_at(c, r) not in _NOT_TARGET:
            return (c, r)
        for radius in range(1, 6):
            for dc in range(-radius, radius + 1):
                for dr in range(-radius, radius + 1):
                    nc, nr = c + dc, r + dr
                    if (0 <= nc < self.maze.cols and 0 <= nr < self.maze.rows
                            and self.maze.tile_at(nc, nr) not in _NOT_TARGET):
                        return (nc, nr)
        return self.spawn_tile

    # ── Métodos de estado ─────────────────────────────────────────────────────

    def frighten(self, duration):
        """Pone el fantasma en modo asustado (baya grande clásica)."""
        if self.state in (Ghost.STATE_EATEN, Ghost.STATE_FROZEN):
            return
        if self.state != Ghost.STATE_FRIGHTENED:
            self._pre_special_state = self.state
            self._reverse_pending = True      # arcade: al asustarse da media vuelta
        self.state           = Ghost.STATE_FRIGHTENED
        self.frightened_timer = duration
        self.path            = []

    def unfrighten(self):
        self.state           = self._pre_special_state or Ghost.STATE_SCATTER
        self.frightened_timer = 0.0
        self._pre_special_state = None

    def freeze(self, duration):
        if self.state == Ghost.STATE_EATEN:
            return
        if self.state != Ghost.STATE_FROZEN:
            self._pre_special_state = self.state
        self.state        = Ghost.STATE_FROZEN
        self.frozen_timer = duration

    def unfreeze(self):
        self.state        = self._pre_special_state or Ghost.STATE_SCATTER
        self.frozen_timer = 0.0
        self._pre_special_state = None

    def get_eaten(self):
        """El fantasma fue comido: camina de regreso a su spawn."""
        self.state = Ghost.STATE_EATEN
        self.path  = []

    def _respawn(self, reset_mode=True):
        """reset_mode=True: reinicio completo (nueva vida en solitario): vuelve al primer
        modo y espera su turno para salir. False: ojos que llegaron a casa: salen
        enseguida y retoman el modo (dispersión/persecución) en que estaban."""
        self.tile_x, self.tile_y = self.spawn_tile
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        # El camino anterior partía de otra casilla: seguirlo lo sacaba del mapa
        self.path       = []
        self.path_timer = 0.0
        self.dir_x = self.dir_y = 0
        self._reverse_pending = False
        if reset_mode:
            self._in_scatter_phase = True
            self._mode_phase = 0
            self._mode_timer = _MODE_SCHEDULE[0][0]
            self.release_timer = GHOST_RELEASE_DELAYS[self.id % len(GHOST_RELEASE_DELAYS)]
        else:
            self.release_timer = 0.0
        self.state = Ghost.STATE_SCATTER if self._in_scatter_phase else Ghost.STATE_CHASE

    # ── BFS ───────────────────────────────────────────────────────────────────

    def _bfs(self, start, goal):
        if start == goal:
            return []
        visited = {start}
        queue   = deque([(start, [])])
        dirs    = [(0, -1), (0, 1), (-1, 0), (1, 0)]
        while queue:
            (cx, cy), path = queue.popleft()
            for dx, dy in dirs:
                nx, ny = cx + dx, cy + dy
                if (nx, ny) in visited:
                    continue
                if self.maze.tile_at(nx, ny) == TILE_WALL:
                    continue
                new_path = path + [(nx, ny)]
                if (nx, ny) == goal:
                    return new_path
                visited.add((nx, ny))
                queue.append(((nx, ny), new_path))
        return []

    # ── Objetivos de persecución por personalidad ─────────────────────────────

    def _get_nearest_player(self, players):
        best, best_dist = None, float("inf")
        for p in players:
            if not p.alive or getattr(p, "is_invisible", False):
                continue
            dist = abs(p.tile_x - self.tile_x) + abs(p.tile_y - self.tile_y)
            if dist < best_dist:
                best_dist, best = dist, p
        return best

    def _clamp_tile(self, c, r):
        return (max(0, min(c, self.maze.cols - 1)),
                max(0, min(r, self.maze.rows - 1)))

    def _chase_target(self, players, ghosts):
        """Calcula el tile objetivo en CHASE según personalidad."""
        near = self._get_nearest_player(players)
        if near is None:
            return self.scatter_corner

        pid = self.id % 4

        # ── Blinky: tile actual del jugador ──────────────────────────────
        if pid == 0:
            return (near.tile_x, near.tile_y)

        # ── Pinky: 4 tiles adelante de la dirección del jugador ──────────
        elif pid == 1:
            pdx = getattr(near, "dx", 0)
            pdy = getattr(near, "dy", 0)
            # (como en el arcade, el objetivo puede caer en una pared: solo importa la distancia)
            return (near.tile_x + pdx * 4, near.tile_y + pdy * 4)

        # ── Inky: reflexión de Blinky a través de 2 tiles adelante del jugador
        elif pid == 2:
            pdx = getattr(near, "dx", 0)
            pdy = getattr(near, "dy", 0)
            pivot_c = near.tile_x + pdx * 2
            pivot_r = near.tile_y + pdy * 2
            # Buscar a Blinky (ghost 0) en la lista
            blinky_c, blinky_r = self.spawn_tile
            if ghosts:
                for g in ghosts:
                    if g.id % 4 == 0:
                        blinky_c, blinky_r = g.tile_x, g.tile_y
                        break
            # Vector de Blinky al pivote, duplicado
            return (pivot_c + (pivot_c - blinky_c), pivot_r + (pivot_r - blinky_r))

        # ── Clyde: persigue si lejos, se va a su esquina si cerca ────────
        else:
            dist = math.hypot(self.tile_x - near.tile_x, self.tile_y - near.tile_y)
            if dist > _CLYDE_FLEE_DIST:
                return (near.tile_x, near.tile_y)
            return self.scatter_corner

    # ── Update principal ──────────────────────────────────────────────────────

    def update(self, dt, players, ghosts=None):
        self.anim_timer += dt

        # ── FROZEN ───────────────────────────────────────────────────────
        if self.state == Ghost.STATE_FROZEN:
            self.frozen_timer -= dt
            if self.frozen_timer <= 0:
                self.unfreeze()
            return

        # ── EATEN: camina de regreso al spawn y reaparece al llegar ─────
        if self.state == Ghost.STATE_EATEN:
            self._move_to(dt, self.spawn_tile)
            sc, sr = self.spawn_tile
            sx = sc * TILE_SIZE + TILE_SIZE // 2
            sy = sr * TILE_SIZE + TILE_SIZE // 2
            at_spawn = ((self.tile_x, self.tile_y) == self.spawn_tile
                        and math.hypot(self.px - sx, self.py - sy) < 3)
            if at_spawn:
                self._respawn(reset_mode=False)    # sale enseguida, en el modo actual
            return

        # ── FRIGHTENED: el reloj del susto corre (también esperando en casa) ─
        if self.state == Ghost.STATE_FRIGHTENED:
            self.frightened_timer -= dt
            if self.frightened_timer <= 0:
                self.unfrighten()

        # ── Esperando su turno dentro de la casa (sube y baja la mirada) ─
        if self.release_timer > 0:
            self.release_timer -= dt
            self.dir_x, self.dir_y = (0, -1) if int(self.anim_timer * 3) % 2 else (0, 1)
            if self.release_timer <= 0:
                self.dir_x = self.dir_y = 0
            return

        if self.state == Ghost.STATE_FRIGHTENED:
            self._move_arcade(dt, players, ghosts, self.speed * GHOST_FRIGHT_SPEED_FACTOR)
            return

        # ── Ciclo scatter / chase (se pausa mientras está asustado) ──────
        self._mode_timer -= dt
        if self._mode_timer <= 0:
            self._advance_mode()

        self._move_arcade(dt, players, ghosts, self.speed)

    # ── Movimiento estilo arcade ──────────────────────────────────────────────

    def _in_house(self):
        return self.maze.tile_at(self.tile_x, self.tile_y) in (TILE_GHOST_SPAWN, TILE_GHOST_DOOR)

    def _passable(self, c, r, in_house):
        """Paredes nunca. La casa (puerta e interior) solo mientras está saliendo de ella;
        desde afuera no se entra (los ojos usan su propio camino)."""
        tile = self.maze.tile_at(c, r)
        if tile == TILE_WALL:
            return False
        if tile in (TILE_GHOST_DOOR, TILE_GHOST_SPAWN):
            return in_house
        return True

    def _target(self, players, ghosts):
        """Casilla objetivo según el modo. Dentro de la casa: la salida (encima de la puerta)."""
        if self._in_house() and self.maze.ghost_door:
            dc, dr = self.maze.ghost_door
            return (dc, dr - 1)
        if self.state == Ghost.STATE_CHASE:
            return self._chase_target(players, ghosts)
        return self.scatter_corner

    def _choose_dir(self, players, ghosts):
        """Decisión del arcade al llegar al centro de una casilla:
        - nunca media vuelta (salvo que no haya otra salida),
        - asustado: dirección al azar,
        - si no: la casilla vecina más cerca EN LÍNEA RECTA del objetivo
          (empates: arriba, izquierda, abajo, derecha)."""
        in_house = self._in_house()
        reverse  = (-self.dir_x, -self.dir_y)
        moving   = (self.dir_x, self.dir_y) != (0, 0)
        options  = [d for d in _DIRS_ARCADE
                    if (in_house or not moving or d != reverse)
                    and self._passable(self.tile_x + d[0], self.tile_y + d[1], in_house)]
        if not options:
            if moving and self._passable(self.tile_x + reverse[0], self.tile_y + reverse[1], in_house):
                options = [reverse]
            else:
                self.dir_x = self.dir_y = 0
                return
        if self.state == Ghost.STATE_FRIGHTENED and not in_house:
            d = random.choice(options)
        else:
            tc, tr = self._target(players, ghosts)
            d = min(options, key=lambda o: (self.tile_x + o[0] - tc) ** 2
                                           + (self.tile_y + o[1] - tr) ** 2)
        self.dir_x, self.dir_y = d

    def _move_arcade(self, dt, players, ghosts, speed):
        """Avanza de centro a centro de casilla; en cada centro decide hacia dónde seguir."""
        # Media vuelta inmediata (cambio de modo / susto), como en el arcade
        if self._reverse_pending:
            self._reverse_pending = False
            if (self.dir_x, self.dir_y) != (0, 0) and not self._in_house():
                # Iba de la casilla actual a la siguiente: ahora regresa
                self.tile_x += self.dir_x
                self.tile_y += self.dir_y
                self.dir_x, self.dir_y = -self.dir_x, -self.dir_y

        remaining = speed * dt
        for _ in range(4):                    # como mucho unas pocas casillas por frame
            if (self.dir_x, self.dir_y) == (0, 0):
                self._choose_dir(players, ghosts)
                if (self.dir_x, self.dir_y) == (0, 0):
                    return
            cx = self.tile_x * TILE_SIZE + TILE_SIZE // 2
            cy = self.tile_y * TILE_SIZE + TILE_SIZE // 2
            tx = cx + self.dir_x * TILE_SIZE
            ty = cy + self.dir_y * TILE_SIZE
            # Mantenerse centrado en el eje perpendicular al movimiento
            if self.dir_x:
                self.py = cy
            else:
                self.px = cx
            dist = abs(tx - self.px) + abs(ty - self.py)
            if remaining < dist:
                self.px += self.dir_x * remaining
                self.py += self.dir_y * remaining
                return
            # Llegó al centro de la siguiente casilla: decidir de nuevo
            self.px, self.py = tx, ty
            self.tile_x += self.dir_x
            self.tile_y += self.dir_y
            remaining -= dist
            self._choose_dir(players, ghosts)

    def _advance_mode(self):
        """Avanza al siguiente tramo del ciclo scatter/chase."""
        schedule = _MODE_SCHEDULE
        phase    = self._mode_phase

        if self._in_scatter_phase:
            # Termina scatter → empieza chase
            self._in_scatter_phase = False
            chase_dur = schedule[phase][1]
            if chase_dur is None:
                # Último tramo: chase indefinido
                self._mode_timer = float("inf")
            else:
                self._mode_timer = chase_dur
            self.state = Ghost.STATE_CHASE
        else:
            # Termina chase → avanza de fase y empieza scatter
            self._mode_phase = min(phase + 1, len(schedule) - 1)
            self._in_scatter_phase = True
            self._mode_timer = schedule[self._mode_phase][0]
            self.state = Ghost.STATE_SCATTER
        # Arcade: en cada cambio de modo todos los fantasmas dan media vuelta
        self._reverse_pending = True

    def _move_to(self, dt, goal):
        """Mueve hacia goal (usado en estado EATEN)."""
        if not self.path:
            start = (self.tile_x, self.tile_y)
            if start != goal:
                self.path = self._bfs(start, goal)
        self._follow_path_step(dt)

    def _follow_path_step(self, dt):
        if not self.path:
            return

        next_tile = self.path[0]
        target_px = next_tile[0] * TILE_SIZE + TILE_SIZE // 2
        target_py = next_tile[1] * TILE_SIZE + TILE_SIZE // 2

        # Dirección del tile actual al siguiente (siempre un solo eje con BFS)
        move_dx = next_tile[0] - self.tile_x
        move_dy = next_tile[1] - self.tile_y

        # El siguiente paso debe estar pegado a la casilla actual; si no, el camino
        # quedó viejo y seguirlo haría que el fantasma se pase de largo y salga del mapa
        if abs(move_dx) + abs(move_dy) != 1:
            self.path = []
            self.path_timer = 0.0
            return

        # Mirar hacia donde va desde que empieza el paso, no al llegar a la casilla
        if move_dx or move_dy:
            self.dir_x, self.dir_y = move_dx, move_dy

        spd  = self.eaten_speed if self.state == Ghost.STATE_EATEN else self.speed
        step = spd * dt

        if move_dx != 0:
            # Movimiento horizontal: bloquear Y en el centro del tile actual
            self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2
            dist = abs(target_px - self.px)
            if dist <= step:
                self.px     = target_px
                self.py     = target_py
                self.tile_x = next_tile[0]
                self.tile_y = next_tile[1]
                self.path.pop(0)
            else:
                self.px += move_dx * step
        else:
            # Movimiento vertical: bloquear X en el centro del tile actual
            self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
            dist = abs(target_py - self.py)
            if dist <= step:
                self.px     = target_px
                self.py     = target_py
                self.tile_x = next_tile[0]
                self.tile_y = next_tile[1]
                self.path.pop(0)
            else:
                self.py += move_dy * step

    # ── Colisión con jugador ──────────────────────────────────────────────────

    def check_player_collision(self, player):
        if not player.alive:
            return False
        if getattr(player, "invincible", False) or getattr(player, "is_god", False):
            return False
        # Regla: el gigante es inmune a los fantasmas (incluso a los ya regenerados);
        # en vez de dañarlo, el servidor hace que se los coma
        if getattr(player, "is_giant", False):
            return False
        if self.state in (Ghost.STATE_EATEN, Ghost.STATE_FRIGHTENED):
            return False

        dist = math.hypot(self.px - player.px, self.py - player.py)
        return dist < self.radius + player.radius - 4

    # ── Serialización ─────────────────────────────────────────────────────────

    def to_dict(self):
        return {
            "id":     self.id,
            "px":     round(self.px, 1),
            "py":     round(self.py, 1),
            "tile_x": self.tile_x,
            "tile_y": self.tile_y,
            "state":  self.state,
            "dir":    [self.dir_x, self.dir_y],
            "fright": round(self.frightened_timer, 1),
            "scared": self._frozen_scared(),
        }

    def from_dict(self, data):
        self.px     = data["px"]
        self.py     = data["py"]
        self.tile_x = data["tile_x"]
        self.tile_y = data["tile_y"]
        self.state  = data["state"]
        self.dir_x, self.dir_y = data.get("dir", (self.dir_x, self.dir_y))
        self.frightened_timer  = data.get("fright", 0.0)
        # Si está congelado estando asustado, recordarlo para dibujarlo asustado
        self._pre_special_state = Ghost.STATE_FRIGHTENED if data.get("scared") else None

    # ── Renderizado ───────────────────────────────────────────────────────────

    @property
    def radius(self):
        return TILE_SIZE // 2 - 2

    @property
    def facing(self):
        if self.dir_x > 0: return "right"
        if self.dir_x < 0: return "left"
        if self.dir_y < 0: return "up"
        if self.dir_y > 0: return "down"
        return "left"

    def _sprite(self, tile_px):
        size  = round((tile_px - 2) * 14 / 13)        # misma escala que Pac-Man
        frame = int(self.anim_timer * 8) % 2          # patitas
        if self.state == Ghost.STATE_EATEN:
            kind = sprites.GHOST_EYES
        elif self.state == Ghost.STATE_FRIGHTENED or self._frozen_scared():
            # Parpadea en blanco cuando le quedan menos de 2 s de susto
            ending = self.frightened_timer < 2.0 and int(self.frightened_timer * 4) % 2 == 0
            kind = sprites.GHOST_SCARED_END if ending else sprites.GHOST_SCARED
        else:
            kind = sprites.GHOST_NORMAL
        return sprites.fantasma(kind, self.id, self.facing, frame, size,
                                frozen=self._frozen_look())

    def _frozen_scared(self):
        """Congelado mientras estaba asustado (al descongelarse sigue asustado)."""
        return (self.state == Ghost.STATE_FROZEN
                and self._pre_special_state == Ghost.STATE_FRIGHTENED)

    def _frozen_look(self):
        """Congelado y sin estar en el parpadeo final de descongelarse."""
        thawing = (self.frozen_timer < FREEZE_BLINK_TIME
                   and int(self.frozen_timer * 8) % 2 == 0)
        return self.state == Ghost.STATE_FROZEN and not thawing

    def draw(self, surface, camera_x=0, camera_y=0, tile_px=None):
        if tile_px is None:
            tile_px = TILE_SIZE
        scale = tile_px / TILE_SIZE
        x = int(self.px * scale) - camera_x
        y = int(self.py * scale) - camera_y
        r = max(1, tile_px // 2 - 2)

        if self._frozen_look():
            # Congelado: sprite de hielo y patitas quietas
            size = round((tile_px - 2) * 14 / 13)
            if self._frozen_scared():
                helado, off = sprites.fantasma_helado_asustado(self.frightened_timer < 2.0, size)
            else:
                helado, off = sprites.fantasma_helado(self.id, self.facing, 0, size)
            if helado:
                surface.blit(helado, (x - off, y - off))
                return

        img = self._sprite(tile_px)
        if img:
            surface.blit(img, img.get_rect(center=(x, y)))
            return

        if self.state == Ghost.STATE_EATEN:
            pygame.draw.circle(surface, WHITE, (x - r//3, y - r//4), r//4)
            pygame.draw.circle(surface, WHITE, (x + r//3, y - r//4), r//4)
            pygame.draw.circle(surface, BLUE,  (x - r//3, y - r//4), r//6)
            pygame.draw.circle(surface, BLUE,  (x + r//3, y - r//4), r//6)
            return

        if self.state == Ghost.STATE_FRIGHTENED:
            # Azul parpadeante cuando quedan <2 s
            if self.frightened_timer < 2.0 and int(self.frightened_timer * 4) % 2 == 0:
                color = WHITE
            else:
                color = (50, 50, 220)
        elif self.state == Ghost.STATE_FROZEN:
            color = ICE_BLUE
        else:
            color = self.color

        body_rect = pygame.Rect(x - r, y - r, r * 2, r * 2)
        pygame.draw.ellipse(surface, color, body_rect)

        base = pygame.Rect(x - r, y, r * 2, r)
        pygame.draw.rect(surface, color, base)

        wave_count = 3
        wave_w     = (r * 2) // wave_count
        offset     = int(self.anim_timer * 4) % 2
        for i in range(wave_count):
            wx = x - r + i * wave_w
            wy = y + r - (wave_w // 2) * ((i + offset) % 2)
            pygame.draw.circle(surface, FLOOR_COLOR, (wx + wave_w // 2, wy), wave_w // 2)

        pygame.draw.circle(surface, WHITE,     (x - r//3, y - r//4), r//3)
        pygame.draw.circle(surface, WHITE,     (x + r//3, y - r//4), r//3)
        pygame.draw.circle(surface, DARK_BLUE, (x - r//3, y - r//4), r//5)
        pygame.draw.circle(surface, DARK_BLUE, (x + r//3, y - r//4), r//5)
