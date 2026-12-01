"""
Modo solitario: Pacman clásico.
Un jugador, fantasmas, bolitas, poder con baya grande. Sin mecánicas multijugador.
"""

import pygame
import random
from settings import *
from maze import Maze
import sprites
import audio
from ghost import Ghost


# Duración del modo asustado de fantasmas (baya clásica)
FRIGHTENED_DURATION = 8.0
FRIGHTENED_COLOR    = (50, 50, 200)

CLASSIC_GHOST_COUNT = 4
CLASSIC_LIVES       = 3
GHOST_POINTS        = 200           # puntos por fantasma comido
CLASSIC_SPEED       = PLAYER_SPEED * TILE_SIZE
CLASSIC_GHOST_SPEED = GHOST_SPEED  * TILE_SIZE


class ClassicPlayer:
    """Jugador del modo solitario, igual al Pacman original."""

    def __init__(self, spawn_tile, maze):
        self.maze   = maze
        self.tile_x, self.tile_y = spawn_tile
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2

        self.dx = 0
        self.dy = 0
        self.queued_dx = 0
        self.queued_dy = 0
        self.speed = CLASSIC_SPEED

        self.alive      = True
        self.lives      = CLASSIC_LIVES
        self.score      = 0
        self.invincible = False
        self.inv_timer  = 0.0

        self.facing      = "right"
        self.mouth_open  = True
        self.mouth_timer = 0.0
        self.mouth_step  = 0          # posición en sprites.PAC_MOUTH_CYCLE

    def set_direction(self, dx, dy):
        self.queued_dx = dx
        self.queued_dy = dy

    def respawn(self, spawn_tile):
        self.tile_x, self.tile_y = spawn_tile
        self.px = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        self.py = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        self.dx = self.dy = 0
        self.queued_dx = self.queued_dy = 0
        self.invincible = True
        self.inv_timer  = 2.0

    def _can_move(self, dx, dy):
        nx, ny = self.tile_x + dx, self.tile_y + dy
        return self.maze.tile_at(nx, ny) not in (TILE_WALL, TILE_GHOST_DOOR)

    def update(self, dt):
        # Invincibilidad post-muerte
        if self.invincible:
            self.inv_timer -= dt
            if self.inv_timer <= 0:
                self.invincible = False

        # Movimiento tile a tile (igual que Player)
        center_x = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        center_y = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        at_center = abs(self.px - center_x) < 2 and abs(self.py - center_y) < 2

        if at_center:
            self.px, self.py = center_x, center_y
            if self.queued_dx != 0 or self.queued_dy != 0:
                if self._can_move(self.queued_dx, self.queued_dy):
                    self.dx, self.dy = self.queued_dx, self.queued_dy
            if not self._can_move(self.dx, self.dy):
                self.dx = self.dy = 0
            if self.dx != 0 or self.dy != 0:
                self.tile_x += self.dx
                self.tile_y += self.dy
                if   self.dx ==  1: self.facing = "right"
                elif self.dx == -1: self.facing = "left"
                elif self.dy == -1: self.facing = "up"
                elif self.dy ==  1: self.facing = "down"

        target_x = self.tile_x * TILE_SIZE + TILE_SIZE // 2
        target_y = self.tile_y * TILE_SIZE + TILE_SIZE // 2
        move = self.speed * dt
        if abs(self.px - target_x) > 0:
            step = min(move, abs(self.px - target_x))
            self.px += step if target_x > self.px else -step
        if abs(self.py - target_y) > 0:
            step = min(move, abs(self.py - target_y))
            self.py += step if target_y > self.py else -step

        # Animación boca
        self.mouth_timer += dt
        if self.mouth_timer >= 0.07:
            self.mouth_timer = 0.0
            self.mouth_step  = (self.mouth_step + 1) % len(sprites.PAC_MOUTH_CYCLE)
            self.mouth_open  = sprites.PAC_MOUTH_CYCLE[self.mouth_step] != sprites.PAC_CERRADA

    def draw(self, surface, cam_x=0, cam_y=0, tile_px=None):
        import math
        if tile_px is None:
            tile_px = TILE_SIZE
        scale = tile_px / TILE_SIZE
        x = int(self.px * scale) - cam_x
        y = int(self.py * scale) - cam_y
        r = max(1, tile_px // 2 - 2)

        # Parpadeo invincible
        if self.invincible and int(self.inv_timer / 0.1) % 2 == 0:
            return

        color = YELLOW
        frame = sprites.PAC_MOUTH_CYCLE[self.mouth_step]
        img   = sprites.pacman(self.facing, frame, max(4, tile_px - 2), color)
        if img:
            surface.blit(img, img.get_rect(center=(x, y)))
        elif self.mouth_open:
            angle_map = {
                "right": (30, 330), "left": (210, 150),
                "up":    (120, 60), "down": (300, 240),
            }
            sa, ea = angle_map.get(self.facing, (30, 330))
            points = [(x, y)]
            steps  = 20
            sr = math.radians(sa)
            er = math.radians(ea)
            if er < sr:
                er += 2 * math.pi
            for i in range(steps + 1):
                angle = sr + (er - sr) * i / steps
                points.append((x + r * math.cos(angle), y - r * math.sin(angle)))
            pygame.draw.polygon(surface, color, points)
        else:
            pygame.draw.circle(surface, color, (x, y), r)


class SoloGame:
    """
    Partida de modo solitario.
    Lógica completa: bolitas, baya grande clásica, vidas, puntuación.
    """

    STATE_PLAYING = "playing"
    STATE_DEAD    = "dead"          # animación de muerte breve
    STATE_WIN     = "win"
    STATE_LOSE    = "lose"

    def __init__(self):
        self.maze    = Maze(num_players=1, map_index=0)
        spawn        = self.maze.player_spawns[0]
        self.player  = ClassicPlayer(spawn, self.maze)
        self.ghosts  = [Ghost(i, self.maze.ghost_spawns[i % len(self.maze.ghost_spawns)],
                              self.maze) for i in range(CLASSIC_GHOST_COUNT)]

        # Baya grande clásica: colocada en 4 esquinas del área jugable
        self.power_pellets = self._place_power_pellets()
        # Las casillas de las bolitas de poder no llevan bolita normal debajo
        for c, r in self.power_pellets:
            if (c, r) in self.maze.dot_positions:
                self.maze.dot_positions.remove((c, r))
                self.maze.set_tile(c, r, TILE_FLOOR)

        self._last_tile    = None       # para cortar el "waka" al pisar una casilla vacía
        self.dots_total    = len(self.maze.dot_positions)
        self.dots_eaten    = 0

        self.state         = SoloGame.STATE_PLAYING
        self.dead_timer    = 0.0        # pausa al morir
        self.dead_duration = 2.2        # ~1.2 s de animación de muerte + aviso
        self.pausa         = 0.0        # pausa al comerse un fantasma
        self._comidos_en_pausa = []     # (fantasma, x, y) para mostrar sus puntos
        self.cuenta_inicio = READY_GO_DURACION   # "READY… GO!": todo quieto hasta que termine
        self._ready_sonado = False

        self._font_large = sprites.fuente(36)
        self._font_med   = sprites.fuente(24)
        self._font_small = sprites.fuente(18)

    def _place_power_pellets(self):
        """4 bayas grandes en esquinas libres del mapa."""
        pad = 3
        candidates = [
            (pad, pad),
            (self.maze.cols - 1 - pad, pad),
            (pad, self.maze.rows - 1 - pad),
            (self.maze.cols - 1 - pad, self.maze.rows - 1 - pad),
        ]
        pellets = []
        for c, r in candidates:
            # Encontrar celda libre cercana
            for dc in range(0, 4):
                for dr in range(0, 4):
                    tc, tr = c + dc, r + dr
                    if self.maze.tile_at(tc, tr) != TILE_WALL:
                        pellets.append((tc, tr))
                        break
                else:
                    continue
                break
        return pellets

    # ── Update principal ──────────────────────────────────────────────────────

    def handle_input(self, keys):
        dx, dy = 0, 0
        if keys[pygame.K_w] or keys[pygame.K_UP]:     dy = -1
        elif keys[pygame.K_s] or keys[pygame.K_DOWN]: dy =  1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:   dx = -1
        elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:dx =  1
        if dx != 0 and dy != 0:
            dx = 0  # si ambos ejes presionados, prioriza vertical
        if dx != 0 or dy != 0:
            self.player.set_direction(dx, dy)

    def update(self, dt):
        # "READY… GO!" del inicio: suena la voz y nada se mueve hasta que termina.
        # La tecla que se presione queda guardada y se aplica al arrancar.
        if self.cuenta_inicio > 0:
            if not self._ready_sonado:
                self._ready_sonado = True
                audio.ready_go()
            self.cuenta_inicio -= dt
            return

        # Sirena mientras se juega y algún fantasma camina (en la muerte y al final, silencio)
        # (la de susto suena mientras dura el efecto de la pastilla)
        jugando = self.state == SoloGame.STATE_PLAYING
        audio.sirena(jugando and any(g.state != Ghost.STATE_FROZEN for g in self.ghosts),
                     jugando and any(g.state == Ghost.STATE_FRIGHTENED for g in self.ghosts),
                     jugando and any(g.state == Ghost.STATE_EATEN for g in self.ghosts))
        if self.state != SoloGame.STATE_PLAYING:
            audio.dejar_de_comer()
        if self.state == SoloGame.STATE_DEAD:
            self.dead_timer -= dt
            if self.dead_timer <= 0:
                self._on_respawn()
            return

        if self.state != SoloGame.STATE_PLAYING:
            return

        # Pausa al comerse un fantasma: no se llama a ningún update, así que tampoco
        # corre el tiempo del susto. La tecla presionada queda guardada para después.
        if self.pausa > 0:
            self.pausa -= dt
            if self.pausa <= 0:
                self._comidos_en_pausa = []
            return

        self.player.update(dt)

        # Fantasmas
        for g in self.ghosts:
            g.update(dt, [self.player], self.ghosts)

        # Recolección de bolitas
        tc, tr = self.player.tile_x, self.player.tile_y
        tile   = self.maze.tile_at(tc, tr)

        # Entró en una casilla nueva sin bolita: el "waka" se corta
        if (tc, tr) != self._last_tile and tile != TILE_DOT:
            audio.dejar_de_comer()
        self._last_tile = (tc, tr)
        audio.actualizar()

        if tile == TILE_DOT:
            self.maze.set_tile(tc, tr, TILE_FLOOR)
            self.player.score += 10
            self.dots_eaten   += 1
            audio.comer_bolita()
            if self.dots_eaten >= self.dots_total:
                self.state = SoloGame.STATE_WIN

        # Baya grande clásica
        for pp in list(self.power_pellets):
            if (tc, tr) == pp:
                self.power_pellets.remove(pp)
                self.player.score += 50
                self._start_frightened()

        # Colisiones jugador-fantasma
        if not self.player.invincible:
            import math
            for g in self.ghosts:
                dist = math.hypot(self.player.px - g.px,
                                  self.player.py - g.py)
                if dist < TILE_SIZE - 4:
                    if g.state == Ghost.STATE_FRIGHTENED:
                        g.get_eaten()
                        audio.comer_fantasma()
                        self.player.score += GHOST_POINTS
                        if PAUSA_COMER_FANTASMA_SOLO > 0:
                            self.pausa = PAUSA_COMER_FANTASMA_SOLO
                            self._comidos_en_pausa.append((g, g.px, g.py))
                    elif g.state not in (Ghost.STATE_EATEN, Ghost.STATE_FRIGHTENED):
                        self._player_hit()
                        return

    def _start_frightened(self):
        for g in self.ghosts:
            g.frighten(FRIGHTENED_DURATION)

    def _player_hit(self):
        # Siempre se ve la animación de muerte; al terminar se decide si sigue o es GAME OVER
        self.player.lives -= 1
        audio.muerte_pacman()
        self.state      = SoloGame.STATE_DEAD
        self.dead_timer = self.dead_duration

    def _death_elapsed(self):
        return self.dead_duration - self.dead_timer

    def _on_respawn(self):
        if self.player.lives <= 0:
            self.state = SoloGame.STATE_LOSE
            return
        self.state = SoloGame.STATE_PLAYING
        spawn      = self.maze.player_spawns[0]
        self.player.respawn(spawn)
        for g in self.ghosts:
            g._respawn()

    # ── Cámara ────────────────────────────────────────────────────────────────

    def _calc_camera(self, surface):
        W, H    = surface.get_width(), surface.get_height()
        tile_px = self.maze.tile_px
        scale   = tile_px / TILE_SIZE
        map_w   = self.maze.cols * tile_px
        map_h   = self.maze.rows * tile_px

        if map_w <= W:
            cam_x = -((W - map_w) // 2)
        else:
            cam_x = int(self.player.px * scale) - W // 2
            cam_x = max(0, min(cam_x, map_w - W))

        if map_h <= H:
            cam_y = -((H - map_h) // 2)
        else:
            cam_y = int(self.player.py * scale) - H // 2
            cam_y = max(0, min(cam_y, map_h - H))

        return cam_x, cam_y

    # ── Renderizado ───────────────────────────────────────────────────────────

    def draw(self, surface):
        surface.fill(DARK_BLUE)
        cam_x, cam_y = self._calc_camera(surface)
        W, H         = surface.get_width(), surface.get_height()

        tile_px = self.maze.tile_px
        self.maze.draw(surface, cam_x, cam_y)
        self._draw_power_pellets(surface, cam_x, cam_y, tile_px)

        death_anim = sprites.PAC_DEATH_FRAMES * sprites.PAC_DEATH_FRAME_TIME
        if self.state == SoloGame.STATE_DEAD:
            # Como en el arcade: los fantasmas desaparecen y Pac-Man se desvanece
            self._draw_player_death(surface, cam_x, cam_y, tile_px)
        elif self.pausa > 0:
            # Como en el arcade: Pac-Man y el fantasma comido se ocultan y en su
            # lugar aparecen los puntos ganados
            comidos = [c[0] for c in self._comidos_en_pausa]
            for g in self.ghosts:
                if g not in comidos:
                    g.draw(surface, cam_x, cam_y, tile_px=tile_px)
            self._draw_ghost_points(surface, cam_x, cam_y, tile_px)
        else:
            for g in self.ghosts:
                g.draw(surface, cam_x, cam_y, tile_px=tile_px)
            self.player.draw(surface, cam_x, cam_y, tile_px=tile_px)
        self._draw_hud(surface)

        if self.cuenta_inicio > 0:
            sprites.dibujar_ready_go(surface, READY_GO_DURACION - self.cuenta_inicio)

        if self.state == SoloGame.STATE_DEAD:
            if self.player.lives > 0 and self._death_elapsed() >= death_anim:
                self._draw_overlay(surface, "¡Perdiste una vida!", RED)
        elif self.state == SoloGame.STATE_WIN:
            self._draw_overlay(surface, "¡GANASTE!", GOLD)
        elif self.state == SoloGame.STATE_LOSE:
            self._draw_overlay(surface, "GAME OVER", RED)

    def _draw_ghost_points(self, surface, cam_x, cam_y, tile_px):
        scale = tile_px / TILE_SIZE
        txt   = self._font_small.render(str(GHOST_POINTS), True, CYAN)
        for _, gx, gy in self._comidos_en_pausa:
            x = int(gx * scale) - cam_x
            y = int(gy * scale) - cam_y
            surface.blit(txt, txt.get_rect(center=(x, y)))

    def _draw_player_death(self, surface, cam_x, cam_y, tile_px):
        frame = int(self._death_elapsed() / sprites.PAC_DEATH_FRAME_TIME)
        if frame >= sprites.PAC_DEATH_FRAMES:
            return
        img = sprites.pacman_muerte(frame, max(4, tile_px - 2), YELLOW)
        if img:
            scale = tile_px / TILE_SIZE
            x = int(self.player.px * scale) - cam_x
            y = int(self.player.py * scale) - cam_y
            surface.blit(img, img.get_rect(center=(x, y)))

    def _draw_power_pellets(self, surface, cam_x, cam_y, tile_px=None):
        if tile_px is None:
            tile_px = TILE_SIZE
        # Como en el arcade: círculo color bolita que parpadea
        if (pygame.time.get_ticks() // 250) % 2:
            return
        for c, r in self.power_pellets:
            x = c * tile_px + tile_px // 2 - cam_x
            y = r * tile_px + tile_px // 2 - cam_y
            pygame.draw.circle(surface, DOT_COLOR, (x, y), max(3, round(tile_px * 0.4)))

    def _draw_hud(self, surface):
        W = surface.get_width()

        # Fondo barra superior
        pygame.draw.rect(surface, BLACK, (0, 0, W, 36))
        pygame.draw.line(surface, GRAY, (0, 36), (W, 36), 1)

        score_txt = sprites.texto_con_numero(self._font_med, "Puntuación:", self.player.score,
                                             "", YELLOW, 3)
        surface.blit(score_txt, (10, 7))

        # Vidas (círculos pequeños)
        lx = W - 20
        for i in range(self.player.lives):
            lx -= 24
            pygame.draw.circle(surface, YELLOW, (lx, 18), 9)

        # Frightened timer (tomamos el mayor de todos los fantasmas asustados)
        fright_t = max((g.frightened_timer for g in self.ghosts
                        if g.state == Ghost.STATE_FRIGHTENED), default=0.0)
        if fright_t > 0:
            ft = self._font_small.render(f"PODER: {fright_t:.1f}s", True, ICE_BLUE)
            surface.blit(ft, (W // 2 - ft.get_width() // 2, 9))

    def _draw_overlay(self, surface, text, color):
        W, H    = surface.get_width(), surface.get_height()
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        surface.blit(overlay, (0, 0))
        txt = self._font_large.render(text, True, color)
        surface.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 30))
        if self.state in (SoloGame.STATE_WIN, SoloGame.STATE_LOSE):
            hint = self._font_small.render("[ESC] Menú principal", True, LIGHT_GRAY)
            surface.blit(hint, (W // 2 - hint.get_width() // 2, H // 2 + 20))
