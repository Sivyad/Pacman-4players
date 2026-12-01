import pygame
import math
from settings import *
import sprites


class HUD:
    """
    HUD de pantalla completa para un jugador (LAN).
    Muestra info del jugador local prominentemente y tabla de los demás.
    """

    def __init__(self, local_player_id, win_xp):
        self.local_id = local_player_id
        self.win_xp   = win_xp
        self._init_fonts()

        # Notificaciones flotantes
        self.notifications = []     # [{text, timer, color}]

        # Muerte súbita: letrero grande al empezar y aviso fijo en la barra superior
        self.en_muerte_subita    = False
        self._aviso_muerte_subita = 0.0
        self._font_muerte_subita  = sprites.fuente(66)
        self._aviso_baya          = 0.0     # "¡Ve por la baya gigante!" (segundos que quedan)
        self._img_aviso_baya      = None

        # Transparencia de los cuadros de abajo cuando tu Pac-Man pasa por detrás
        self.foco   = None          # rectángulo en pantalla de tu Pac-Man (lo pone el cliente)
        self._alfa  = {}            # opacidad actual de cada cuadro (sube/baja suave)
        self._dt    = 0.0
        self._capa  = None          # superficie auxiliar para dibujar un cuadro transparente

    def anuncio_baya_gigante(self):
        """Letrero grande cuando la baya gigante aparece por primera vez en la partida."""
        self._aviso_baya = BAYA_AVISO_SEG

    def muerte_subita(self):
        self.en_muerte_subita     = True
        self._aviso_muerte_subita = MUERTE_SUBITA_AVISO_SEG
        self.notifications        = []      # que el letrero no se encime con otros avisos

    def _init_fonts(self):
        pygame.font.init()
        self.font_large  = sprites.fuente(28)
        self.font_medium = sprites.fuente(20)
        self.font_small  = sprites.fuente(15)
        self.font_tiny   = sprites.fuente(12)

    # ── Notificaciones ────────────────────────────────────────────────────────

    def notify(self, text, color=WHITE, duration=2.5, soft=False):
        """soft=True: semitransparente y se desvanece al final, para no tapar el mapa."""
        self.notifications.append({"text": text, "timer": duration, "color": color,
                                   "soft": soft})

    def update(self, dt):
        self._dt = dt
        self._aviso_muerte_subita = max(0.0, self._aviso_muerte_subita - dt)
        self._aviso_baya          = max(0.0, self._aviso_baya - dt)
        self.notifications = [n for n in self.notifications
                              if (n.__setitem__("timer", n["timer"] - dt) or True)
                              and n["timer"] > 0]

    # ── Draw principal ────────────────────────────────────────────────────────

    def draw(self, surface, players, match_timer, item_manager):
        """
        surface      : pantalla completa del jugador local
        players      : lista de todos los Player
        match_timer  : segundos restantes de partida
        item_manager : para mostrar timer de baya gigante
        """
        local = next((p for p in players if p.id == self.local_id), None)
        W, H  = surface.get_size()

        self._draw_top_bar(surface, players, match_timer)

        if local:
            self._panel(surface, "escudos", self._rect_local_panel(W, H),
                        lambda s: self._draw_local_panel(s, local))
            self._panel(surface, "inventario", self._rect_inventario(W, H),
                        lambda s: self._draw_inventory(s, local))

        self._panel(surface, "puntuacion", self._rect_scoreboard(W, H, len(players)),
                    lambda s: self._draw_scoreboard(s, players))
        self._draw_giant_berry_timer(surface, item_manager)
        self._draw_notifications(surface, surface.get_width())
        self._draw_aviso_baya(surface)
        self._draw_muerte_subita(surface)

    # ── Cuadros que se vuelven transparentes ──────────────────────────────────

    def _panel(self, surface, clave, rect, dibujar):
        """Dibuja un cuadro del HUD. Si tu Pac-Man está detrás (o muy cerca), el cuadro
        se aclara poco a poco hasta HUD_ALFA_DEBAJO; al alejarte vuelve a verse normal."""
        detras = self.foco is not None and self.foco.colliderect(rect.inflate(16, 16))
        objetivo = HUD_ALFA_DEBAJO if detras else 255
        alfa = self._alfa.get(clave, 255)
        paso = self._dt * (255 - HUD_ALFA_DEBAJO) / max(0.01, HUD_FUNDIDO_SEG)
        alfa = min(objetivo, alfa + paso) if alfa < objetivo else max(objetivo, alfa - paso)
        self._alfa[clave] = alfa

        if alfa >= 255:
            dibujar(surface)                 # caso normal: directo, sin costo extra
            return
        # Se dibuja en una capa transparente del tamaño de la pantalla (así las funciones
        # de dibujo no cambian) y se copia solo el cuadro, con la opacidad que toca
        if self._capa is None or self._capa.get_size() != surface.get_size():
            self._capa = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        rect = rect.clip(self._capa.get_rect())
        if rect.w <= 0 or rect.h <= 0:
            return
        self._capa.set_clip(rect)
        self._capa.fill((0, 0, 0, 0), rect)
        dibujar(self._capa)
        self._capa.set_clip(None)
        trozo = self._capa.subsurface(rect).copy()
        trozo.set_alpha(int(alfa))
        surface.blit(trozo, rect)

    def _rect_local_panel(self, W, H):
        return pygame.Rect(10, H - 100, 260, 90)

    def _rect_inventario(self, W, H):
        slot_size, gap = 52, 8
        total_w = 3 * slot_size + 2 * gap
        return pygame.Rect(W // 2 - total_w // 2, H - slot_size - 10, total_w, slot_size)

    def _rect_scoreboard(self, W, H, n):
        board_w, board_h = 230, n * 22 + 28
        return pygame.Rect(W - board_w - 10, H - board_h - 10, board_w, board_h)

    def _draw_aviso_baya(self, surface):
        """'¡Ve por la baya gigante!': grande, con borde negro grueso; aparece con un
        pequeño "golpe" de zoom y los últimos 0.6 s se desvanece."""
        t = self._aviso_baya
        if t <= 0:
            return
        if self._img_aviso_baya is None:                     # se dibuja una sola vez
            self._img_aviso_baya = sprites.texto_con_borde(
                self._font_muerte_subita, "¡VE POR LA BAYA GIGANTE!", BAYA_AVISO_COLOR, 6)
        img = self._img_aviso_baya
        W, H = surface.get_width(), surface.get_height()
        if img.get_width() > W - 20:                         # ventana angosta: que quepa
            esc = (W - 20) / img.get_width()
            img = pygame.transform.scale(img, (int(img.get_width() * esc),
                                               int(img.get_height() * esc)))
        transcurrido = BAYA_AVISO_SEG - t
        if transcurrido < 0.15:                              # entra con un golpe de zoom
            esc = 1.0 + (0.15 - transcurrido) * 2.5
            img = pygame.transform.scale(img, (int(img.get_width() * esc),
                                               int(img.get_height() * esc)))
        else:
            img = img.copy()
        img.set_alpha(int(255 * min(1.0, t / 0.6)))
        surface.blit(img, img.get_rect(center=(W // 2, H // 2 - 20)))

    def _draw_muerte_subita(self, surface):
        """Letrero grande, rojo y con borde negro; los últimos 0.6 s se desvanece."""
        t = self._aviso_muerte_subita
        if t <= 0:
            return
        txt = sprites.texto_con_borde(self._font_muerte_subita, "¡MUERTE SÚBITA!", RED, 6)
        txt.set_alpha(int(255 * min(1.0, t / 0.6)))
        W, H = surface.get_width(), surface.get_height()
        surface.blit(txt, txt.get_rect(center=(W // 2, H // 2 - 20)))

    # ── Barra superior (timer + XP objetivo) ─────────────────────────────────

    def _draw_top_bar(self, surface, players, match_timer):
        W = surface.get_width()
        bar = pygame.Rect(0, 0, W, 36)
        pygame.draw.rect(surface, (20, 20, 40), bar)
        pygame.draw.line(surface, GRAY, (0, 36), (W, 36), 1)

        # Timer central (en muerte súbita, el aviso en su lugar)
        if self.en_muerte_subita:
            if int(pygame.time.get_ticks() / 400) % 2 == 0:      # parpadea
                timer_txt = self.font_large.render("MUERTE SÚBITA", True, RED)
                surface.blit(timer_txt, (W // 2 - timer_txt.get_width() // 2, 4))
        else:
            mins  = int(match_timer) // 60
            secs  = int(match_timer) % 60
            color = RED if match_timer < 30 else WHITE
            timer_txt = self.font_large.render(f"{mins}:{secs:02d}", True, color)
            surface.blit(timer_txt, (W // 2 - timer_txt.get_width() // 2, 4))

        # XP objetivo
        goal_txt = self.font_small.render(f"Meta: {self.win_xp} XP", True, GRAY)
        surface.blit(goal_txt, (W - goal_txt.get_width() - 10, 10))

    # ── Panel inferior izquierdo: jugador local ───────────────────────────────

    def _draw_local_panel(self, surface, player):
        H = surface.get_height()
        panel_x, panel_y = 10, H - 100
        panel_w, panel_h = 260, 90

        bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 160))
        surface.blit(bg, (panel_x, panel_y))
        pygame.draw.rect(surface, player.color,
                         (panel_x, panel_y, panel_w, panel_h), 2)

        # Nombre + XP
        name = sprites.texto_con_numero(self.font_medium, f"P{player.id + 1}  —", player.xp,
                                        "XP", player.color, 3)
        surface.blit(name, (panel_x + 8, panel_y + 6))

        # Escudos
        self._draw_shields(surface, player, panel_x + 8, panel_y + 34)

        # Estado activo
        states = []
        if player.is_giant:
            states.append((f"GIGANTE {player.giant_timer:.1f}s", PURPLE))
        if player.is_invisible:
            states.append((f"INVISIBLE {player.invisible_timer:.1f}s", PURPLE))
        if player.is_god:
            states.append((f"GOD {player.god_timer:.1f}s", GOLD))
        if player.is_frozen:
            states.append(("CONGELADO", CELESTE))

        for i, (txt, col) in enumerate(states):
            st = self.font_tiny.render(txt, True, col)
            surface.blit(st, (panel_x + 8, panel_y + 60 + i * 14))

    def _draw_shields(self, surface, player, x, y):
        label = self.font_small.render("Escudos:", True, LIGHT_GRAY)
        surface.blit(label, (x, y))
        radius = 7
        sx = x + label.get_width() + 10 + radius      # centro del primer escudo
        cy = y + label.get_height() // 2              # centrado con el texto
        for i in range(MAX_SHIELDS):
            color = CYAN if i < player.shields else GRAY
            center = (sx + i * (radius * 2 + 6), cy)
            pygame.draw.circle(surface, color, center, radius)
            pygame.draw.circle(surface, WHITE, center, radius, 1)

    # ── Inventario (esquina inferior central) ─────────────────────────────────

    def _draw_inventory(self, surface, player):
        W, H = surface.get_width(), surface.get_height()
        slot_size = 52
        gap       = 8
        total_w   = 3 * slot_size + 2 * gap
        start_x   = W // 2 - total_w // 2
        start_y   = H - slot_size - 10

        for i in range(MAX_INVENTORY):
            sx = start_x + i * (slot_size + gap)
            sy = start_y
            rect = pygame.Rect(sx, sy, slot_size, slot_size)

            # Fondo
            bg_color = (30, 30, 50) if i < len(player.inventory) else (15, 15, 25)
            pygame.draw.rect(surface, bg_color, rect)

            # Borde: color de baya o gris
            if i < len(player.inventory):
                baya  = player.inventory[i]
                color = BAYA_COLORS[baya]
                pygame.draw.rect(surface, color, rect, 2)

                icon = sprites.baya(baya, 32)
                if icon:
                    surface.blit(icon, (sx + (slot_size - 32) // 2, sy + 4))
                else:
                    self._draw_baya_icon(surface, baya,
                                         sx + slot_size // 2,
                                         sy + slot_size // 2 + 4)

                # Cooldown overlay
                cd = player.item_cooldowns.get(i, 0.0)
                if cd > 0:
                    ratio = cd / ITEM_COOLDOWN
                    overlay = pygame.Surface((slot_size, int(slot_size * ratio)),
                                             pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 160))
                    surface.blit(overlay, (sx, sy + slot_size - int(slot_size * ratio)))
                    cd_txt = self.font_tiny.render(f"{cd:.1f}", True, WHITE)
                    surface.blit(cd_txt, (sx + slot_size // 2 - cd_txt.get_width() // 2,
                                          sy + slot_size // 2 - 6))

                # Bloqueada mientras es gigante: oscurecida y tachada
                if player.is_giant:
                    overlay = pygame.Surface((slot_size, slot_size), pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 170))
                    surface.blit(overlay, (sx, sy))
                    m = 10
                    pygame.draw.line(surface, RED, (sx + m, sy + m),
                                     (sx + slot_size - m, sy + slot_size - m), 3)
                    pygame.draw.line(surface, RED, (sx + slot_size - m, sy + m),
                                     (sx + m, sy + slot_size - m), 3)
            else:
                pygame.draw.rect(surface, GRAY, rect, 1)

            # Tecla de uso
            key_txt = self.font_tiny.render(f"[{i + 1}]", True, LIGHT_GRAY)
            surface.blit(key_txt, (sx + slot_size // 2 - key_txt.get_width() // 2,
                                   sy + slot_size - 14))

    def _draw_baya_icon(self, surface, baya, cx, cy):
        r = 10
        if baya == BAYA_ICE:
            for angle in [0, 60, 120]:
                rad = math.radians(angle)
                x1  = cx + int(r * math.cos(rad))
                y1  = cy + int(r * math.sin(rad))
                x2  = cx - int(r * math.cos(rad))
                y2  = cy - int(r * math.sin(rad))
                pygame.draw.line(surface, ICE_BLUE, (x1, y1), (x2, y2), 2)
        elif baya == BAYA_INVISIBLE:
            pygame.draw.circle(surface, PURPLE, (cx, cy), r, 2)
            pygame.draw.line(surface, PURPLE,
                             (cx - r, cy + r // 2), (cx + r, cy + r // 2), 2)
        elif baya == BAYA_GOD:
            for i in range(5):
                angle = math.radians(i * 72 - 90)
                ex = cx + int(r * math.cos(angle))
                ey = cy + int(r * math.sin(angle))
                pygame.draw.line(surface, GOLD, (cx, cy), (ex, ey), 2)

    # ── Tabla de posiciones (esquina inferior derecha) ────────────────────────

    def _draw_scoreboard(self, surface, players):
        W, H  = surface.get_width(), surface.get_height()
        sorted_players = sorted(players, key=lambda p: p.xp, reverse=True)

        row_h    = 22
        board_w  = 230
        bar_x    = 115                 # columnas: etiqueta | puntaje | barra | escudos
        bar_w    = board_w - bar_x - 40
        board_h  = len(players) * row_h + 28
        bx       = W - board_w - 10
        by       = H - board_h - 10

        bg = pygame.Surface((board_w, board_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 150))
        surface.blit(bg, (bx, by))
        pygame.draw.rect(surface, GRAY, (bx, by, board_w, board_h), 1)

        title = self.font_small.render("PUNTUACIÓN", True, LIGHT_GRAY)
        surface.blit(title, (bx + board_w // 2 - title.get_width() // 2, by + 4))

        for i, p in enumerate(sorted_players):
            ry = by + 26 + i * row_h
            # Resaltar jugador local
            if p.id == self.local_id:
                pygame.draw.rect(surface, (40, 40, 70), (bx + 2, ry, board_w - 4, row_h - 2))

            indicator = "> " if p.id == self.local_id else "  "
            status    = "" if p.alive else " [X]"
            xp_bar_w  = int(min(1.0, p.xp / self.win_xp) * bar_w)
            color     = p.color if p.alive else GRAY

            # Barra de XP
            pygame.draw.rect(surface, (40, 40, 40), (bx + bar_x, ry + 4, bar_w, 14))
            pygame.draw.rect(surface, p.color,      (bx + bar_x, ry + 4, xp_bar_w, 14))

            row_txt = self.font_small.render(f"{indicator}P{p.id + 1}{status}", True, color)
            surface.blit(row_txt, (bx + 4, ry + 2))
            xp_img = sprites.numero(p.xp, 2, color)
            surface.blit(xp_img, (bx + bar_x - 6 - xp_img.get_width(),
                                  ry + (row_h - 2 - xp_img.get_height()) // 2))

            # Escudos pequeños
            for s in range(MAX_SHIELDS):
                sc = CYAN if s < p.shields else (50, 50, 50)
                pygame.draw.circle(surface, sc,
                                   (bx + board_w - 10 - s * 10, ry + row_h // 2), 4)

    # ── Timer baya gigante (esquina superior derecha bajo barra) ──────────────

    def _draw_giant_berry_timer(self, surface, item_manager):
        W   = surface.get_width()
        t   = item_manager.giant_berry_respawn_time()
        active = item_manager.giant_berry.active

        bx, by = W - 160, 44
        # Está encima del mapa: con borde negro
        if active:
            txt = sprites.texto_con_borde(self.font_small, "Baya gigante: ACTIVA", PURPLE,
                                          BORDE_TEXTO_CHICO)
        else:
            txt = sprites.texto_con_borde(self.font_small, f"Baya gigante: {t:.0f}s", GRAY,
                                          BORDE_TEXTO_CHICO)
        surface.blit(txt, (bx, by))

    # ── Notificaciones flotantes (centro pantalla) ────────────────────────────

    def _draw_notifications(self, surface, width):
        H  = surface.get_height()
        cy = H // 2 - 60

        for i, n in enumerate(self.notifications[-3:]):
            if n.get("soft"):
                alpha = int(SOFT_NOTIFY_ALPHA * min(1.0, n["timer"] / SOFT_NOTIFY_FADE))
            else:
                alpha = min(255, int(255 * (n["timer"] / 2.5)))
            # Letras con borde negro para que se lean encima del mapa; el borde se
            # desvanece junto con las letras
            txt = sprites.texto_con_borde(self.font_large, n["text"], n["color"], BORDE_TEXTO)
            txt.set_alpha(alpha)
            surface.blit(txt, (width // 2 - txt.get_width() // 2, cy + i * 44))
