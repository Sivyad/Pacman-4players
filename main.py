"""
Punto de entrada del juego.
Gestiona el menú principal y la transición entre modos.
"""

import os
import pygame
import sys
import threading
from settings import *
from game import SoloGame
from client import GameClient
from server import GameServer
from network import get_local_ip
import sprites
import audio
import config
from menu_fondo import FondoMenu


# ── Estados de la aplicación ──────────────────────────────────────────────────
APP_MENU        = "menu"
APP_SOLO        = "solo"
APP_MP_HOST     = "mp_host"     # crear sala LAN
APP_MP_JOIN     = "mp_join"     # unirse a sala LAN
APP_MP_LOBBY    = "mp_lobby"
APP_MP_PLAYING  = "mp_playing"
APP_CONFIG      = "config"


class TextInput:
    """Campo de texto simple para ingreso de IP y nombre."""

    def __init__(self, x, y, w, h, placeholder="", max_len=30):
        self.rect        = pygame.Rect(x, y, w, h)
        self.placeholder = placeholder
        self.max_len     = max_len
        self.text        = ""
        self.cursor      = 0
        self.active      = False
        self.font        = sprites.fuente(20)
        self.cursor_timer = 0.0

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(event.pos)
            if self.active:
                self.cursor = len(self.text)
        if event.type != pygame.KEYDOWN or not self.active:
            return
        self.cursor_timer = 0.0
        if event.key == pygame.K_BACKSPACE:
            if self.cursor > 0:
                self.text   = self.text[:self.cursor - 1] + self.text[self.cursor:]
                self.cursor -= 1
        elif event.key == pygame.K_DELETE:
            self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
        elif event.key == pygame.K_LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif event.key == pygame.K_RIGHT:
            self.cursor = min(len(self.text), self.cursor + 1)
        elif event.key == pygame.K_HOME:
            self.cursor = 0
        elif event.key == pygame.K_END:
            self.cursor = len(self.text)
        elif event.unicode and event.unicode.isprintable():
            if len(self.text) < self.max_len:
                self.text   = self.text[:self.cursor] + event.unicode + self.text[self.cursor:]
                self.cursor += 1

    def update(self, dt):
        self.cursor_timer += dt

    def draw(self, surface):
        # Caja pixelada hundida; con el contorno amarillo cuando está activa
        sprites.caja_pixel(surface, self.rect, (24, 24, 52), hundida=True,
                           borde=YELLOW if self.active else GRAY)

        display = self.text if self.text else self.placeholder
        color   = WHITE if self.text else GRAY
        txt     = self.font.render(display, True, color)
        surface.blit(txt, (self.rect.x + 16,
                           self.rect.y + self.rect.height // 2 - txt.get_height() // 2))

        if self.active and int(self.cursor_timer * 2) % 2 == 0:
            cx = self.rect.x + 16 + self.font.size(self.text[:self.cursor])[0] + 1
            cy = self.rect.y + 6
            pygame.draw.line(surface, WHITE, (cx, cy),
                             (cx, cy + self.rect.height - 12), 2)


class Button:
    """Botón clickeable simple."""

    def __init__(self, x, y, w, h, text, color=YELLOW, text_color=BLACK):
        self.rect       = pygame.Rect(x, y, w, h)
        self.text       = text
        self.color      = color
        self.text_color = text_color
        self.hovered    = False
        self.pressed    = False
        self.font       = sprites.fuente(22)

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
            if not self.hovered:
                self.pressed = False
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.pressed = False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
                audio.boton()          # sonido de "machucar" el botón
                return True
        return False

    def draw(self, surface):
        # Botón pixel art: más claro al pasar el mouse; al hacer clic se "hunde"
        if self.pressed and not pygame.mouse.get_pressed()[0]:
            self.pressed = False       # se soltó el mouse en otra pantalla
        color =tuple(min(255, c + 40) for c in self.color) if self.hovered else self.color
        sprites.caja_pixel(surface, self.rect, color, hundida=self.pressed)
        txt = self.font.render(self.text, True, self.text_color)
        dy  = 2 if self.pressed else 0
        surface.blit(txt, (self.rect.centerx - txt.get_width() // 2,
                           self.rect.centery - txt.get_height() // 2 + dy))


class Slider:
    """Barra de volumen pixelada (0 % a 100 %). Se arrastra o se hace clic en ella."""

    def __init__(self, x, y, w, valor, color):
        self.rect     = pygame.Rect(x, y, w, 28)
        self.valor    = valor
        self.color    = color
        self.dragging = False

    def _desde_mouse(self, mx):
        bruto = (mx - self.rect.x) / self.rect.w
        nuevo = round(max(0.0, min(1.0, bruto)) * 20) / 20     # pasos de 5 %
        cambio = nuevo != self.valor
        self.valor = nuevo
        return cambio

    def handle_event(self, event):
        """Devuelve "cambio" mientras se mueve y "soltado" al soltar el mouse."""
        zona = self.rect.inflate(16, 16)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and zona.collidepoint(event.pos):
            self.dragging = True
            return "cambio" if self._desde_mouse(event.pos[0]) else None
        if event.type == pygame.MOUSEMOTION and self.dragging:
            return "cambio" if self._desde_mouse(event.pos[0]) else None
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return "soltado"
        return None

    def draw(self, surface):
        sprites.caja_pixel(surface, self.rect, (24, 24, 52), hundida=True)
        lleno = int((self.rect.w - 16) * self.valor)
        if lleno > 0:
            pygame.draw.rect(surface, self.color, (self.rect.x + 8, self.rect.y + 8, lleno, self.rect.h - 16))
        # Perilla: cuadrito pixelado
        kx = self.rect.x + 8 + lleno - 12
        sprites.caja_pixel(surface, (kx, self.rect.y - 6, 24, self.rect.h + 12), WHITE)


class App:
    """Aplicación principal."""

    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 2, 512)   # búfer chico: efectos sin retraso
        pygame.init()
        if sys.platform == "win32":
            # Sin esto, Windows agrupa el juego como "Python" y la barra de tareas
            # muestra el icono de Python en vez del nuestro
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Pacman4Players.Juego")
        icono = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "assets", "sprites", "icono.png")
        if os.path.exists(icono):
            pygame.display.set_icon(pygame.image.load(icono))   # antes de crear la ventana
        self.screen = pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption(TITLE)
        self.clock  = pygame.time.Clock()
        self.state  = APP_MENU

        # Juego solitario
        self.solo_game = None

        # Multijugador
        self.server     = None
        self.client     = None
        self.host_mode  = False     # True si este proceso es también el host

        # Fonts
        self.font_title  = sprites.fuente(60)
        self.font_large  = sprites.fuente(32)
        self.font_medium = sprites.fuente(22)
        self.font_small  = sprites.fuente(16)

        self._build_menu()
        self._build_join_ui()
        self.fondo_menu = FondoMenu()   # animación detrás del menú principal
        self._dt_menu   = 0.0
        self._layout_size = None
        self._key_repeat  = False

        # Opciones guardadas del jugador (config.json)
        self.cfg = config.cargar()
        self._build_config_ui()
        audio.aplicar_volumenes(self.cfg["volumen_musica"], self.cfg["volumen_efectos"])
        if self.cfg["pantalla_completa"]:
            self._set_pantalla_completa(True)

        # Cargar todo el audio ahora (~1 s) para que no se trabe nada durante las partidas
        self.screen.fill(DARK_BLUE)
        cargando = sprites.texto_con_borde(self.font_medium, "Cargando...", YELLOW, 2)
        self.screen.blit(cargando, cargando.get_rect(center=self.screen.get_rect().center))
        pygame.display.flip()
        pygame.event.pump()             # que Windows no marque la ventana como "no responde"
        audio.precargar_todo()
        self.name_input.text   = self.cfg["nombre"]
        self.name_input.cursor = len(self.name_input.text)

    def _set_pantalla_completa(self, activa):
        if activa:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
        self._layout_size = None        # recolocar todo con el nuevo tamaño

    # ── Construcción de UI ────────────────────────────────────────────────────

    def _apply_layout(self):
        """Recoloca botones y campos respecto al tamaño actual de la ventana."""
        size = self.screen.get_size()
        if size == self._layout_size:
            return
        self._layout_size = size
        W, H = size
        cx, cy = W // 2, H // 2

        self.menu_buttons["solo"].rect.topleft   = (cx - 160, cy - 84)
        self.menu_buttons["multi"].rect.topleft  = (cx - 160, cy - 12)
        self.menu_buttons["config"].rect.topleft = (cx - 160, cy + 60)
        self.menu_buttons["quit"].rect.topleft   = (cx - 160, cy + 132)

        # Configuración: etiquetas a la izquierda (terminan en cx - 140), controles desde cx - 120
        self.cfg_musica.rect.topleft    = (cx - 120, cy - 146)
        self.cfg_efectos.rect.topleft   = (cx - 120, cy - 76)
        self.cfg_pantalla.rect.topleft  = (cx - 120, cy - 12)
        self.cfg_nombre.rect.topleft    = (cx - 120, cy + 58)
        self.cfg_volver.rect.topleft    = (cx - 112, cy + 150)

        self.name_input.rect.topleft = (cx - 190, cy - 120)
        self.ip_input.rect.topleft   = (cx - 190, cy - 50)
        self.host_btn.rect.topleft   = (cx - 190, cy + 20)
        self.join_btn.rect.topleft   = (cx + 6,   cy + 20)
        self.back_btn.rect.topleft   = (cx - 80,  cy + 90)
        self.start_btn.rect.topleft  = (cx - 130, H - 170)
        self.salir_si.rect.topleft   = (cx - 208, cy + 10)
        self.salir_no.rect.topleft   = (cx + 12,  cy + 10)

    def _build_menu(self):
        W, H = SCREEN_WIDTH, SCREEN_HEIGHT
        cx   = W // 2
        self.menu_buttons = {
            "solo": Button(cx - 160, H // 2 - 60, 320, 56,
                           "Modo Solitario", YELLOW, BLACK),
            "multi": Button(cx - 160, H // 2 + 20, 320, 56,
                            "Multijugador LAN", CYAN, BLACK),
            "config": Button(cx - 160, H // 2 + 60, 320, 56,
                             "Configuración", ORANGE, BLACK),
            "quit": Button(cx - 160, H // 2 + 100, 320, 56,
                           "Salir", RED, WHITE),
        }

    def _build_join_ui(self):
        W, H = SCREEN_WIDTH, SCREEN_HEIGHT
        cx   = W // 2
        self.name_input = TextInput(cx - 190, H // 2 - 120, 380, 44,
                                    placeholder="Tu nombre", max_len=20)
        self.ip_input   = TextInput(cx - 190, H // 2 - 50, 380, 44,
                                    placeholder="Ej: 192.168.1.5")
        self.host_btn   = Button(cx - 190, H // 2 + 20,  184, 48,
                                 "Crear sala", GREEN, BLACK)
        self.join_btn   = Button(cx + 6,   H // 2 + 20,  184, 48,
                                 "Unirse",    CYAN,  BLACK)
        self.back_btn   = Button(cx - 80,  H // 2 + 90,  160, 40,
                                 "← Volver",  GRAY,  WHITE)
        self.mp_error   = ""

        # Lobby: botón iniciar (solo host)
        self.start_btn  = Button(cx - 130, H - 170, 260, 50,
                                 "Iniciar Partida", GREEN, BLACK)

        # Mini menú al presionar ESC en plena partida
        self.salir_abierto = False
        self.salir_si = Button(0, 0, 196, 48, "Sí, salir",  RED,   WHITE)
        self.salir_no = Button(0, 0, 196, 48, "No, seguir", GREEN, BLACK)

    def _build_config_ui(self):
        self.cfg_musica   = Slider(0, 0, 320, self.cfg["volumen_musica"], CYAN)
        self.cfg_efectos  = Slider(0, 0, 320, self.cfg["volumen_efectos"], YELLOW)
        self.cfg_pantalla = Button(0, 0, 124, 48, "", GREEN, BLACK)
        self.cfg_nombre   = TextInput(0, 0, 320, 44, placeholder="Sin nombre", max_len=20)
        self.cfg_volver   = Button(0, 0, 224, 48, "← Volver", GRAY, WHITE)
        self._actualizar_boton_pantalla()

    def _actualizar_boton_pantalla(self):
        activa = self.cfg["pantalla_completa"]
        self.cfg_pantalla.text  = "SÍ" if activa else "NO"
        self.cfg_pantalla.color = GREEN if activa else GRAY
        self.cfg_pantalla.text_color = BLACK if activa else WHITE

    # ── Loop principal ────────────────────────────────────────────────────────

    def run(self):
        running = True
        while running:
            dt     = self.clock.tick(FPS) / 1000.0
            events = pygame.event.get()

            for event in events:
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._on_escape()

            self._apply_layout()
            self._update(dt, events)
            self._draw()
            pygame.display.flip()

        self._cleanup()
        pygame.quit()
        sys.exit()

    def _on_escape(self):
        if self.state == APP_CONFIG:
            self._salir_config()

        elif self._en_plena_partida():
            # En plena partida ESC no sale directo: abre (o cierra) el "¿Deseas salir?"
            if self.salir_abierto:
                self._cerrar_salir()
            else:
                self.salir_abierto = True
                for b in (self.salir_si, self.salir_no):
                    b.pressed = b.hovered = False

        elif self.state == APP_SOLO:              # pantalla de victoria/derrota
            self._go_menu()

        elif self.state in (APP_MP_HOST, APP_MP_JOIN):
            self._go_menu()

        elif self.state in (APP_MP_LOBBY, APP_MP_PLAYING):
            self._disconnect()
            self._go_menu()

    # ── Mini menú "¿Deseas salir?" ────────────────────────────────────────────

    def _en_plena_partida(self):
        """True mientras se juega (no en la pantalla final ni en la sala)."""
        if self.state == APP_SOLO:
            return self.solo_game is not None and self.solo_game.state in (
                SoloGame.STATE_PLAYING, SoloGame.STATE_DEAD)
        if self.state == APP_MP_PLAYING:
            return self.client is not None and self.client.state == GameClient.STATE_PLAYING
        return False

    def _cerrar_salir(self):
        self.salir_abierto = False
        for b in (self.salir_si, self.salir_no):
            b.pressed = b.hovered = False

    def _update_salir(self, events):
        """Devuelve True si se eligió salir (ya se volvió al menú)."""
        for event in events:
            if self.salir_si.handle_event(event) or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_s):
                self._cerrar_salir()
                if self.state == APP_MP_PLAYING:
                    self._disconnect()
                self._go_menu()
                return True
            if self.salir_no.handle_event(event) or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_n):
                self._cerrar_salir()
                return False
        return False

    def _draw_salir(self):
        W, H = self.screen.get_width(), self.screen.get_height()
        cx, cy = W // 2, H // 2
        velo = pygame.Surface((W, H), pygame.SRCALPHA)
        velo.fill((0, 0, 0, 150))                  # oscurece el juego de fondo
        self.screen.blit(velo, (0, 0))
        sprites.caja_pixel(self.screen, (cx - 240, cy - 110, 480, 200), DARK_BLUE)
        t = sprites.texto_con_borde(self.font_large, "¿Deseas salir?", YELLOW, 3)
        self.screen.blit(t, (cx - t.get_width() // 2, cy - 84))
        sub = "La partida está en pausa" if self.state == APP_SOLO else "La partida sigue mientras decides"
        s = self.font_small.render(sub, True, LIGHT_GRAY)
        self.screen.blit(s, (cx - s.get_width() // 2, cy - 36))
        self.salir_si.draw(self.screen)
        self.salir_no.draw(self.screen)

    def _go_menu(self):
        # Desde la pantalla de IP o la sala la música del menú sigue sin cortarse;
        # solo al salir de una partida se calla todo
        if self.state not in (APP_MENU, APP_CONFIG, APP_MP_HOST, APP_MP_JOIN, APP_MP_LOBBY):
            audio.detener_todo()
        self.state     = APP_MENU
        self.solo_game = None
        self.mp_error  = ""

    def _disconnect(self):
        if self.client:
            self.client.disconnect()
            self.client = None
        if self.server:
            self.server.stop()
            self.server = None
        self.host_mode = False

    # ── Update ────────────────────────────────────────────────────────────────

    def _update(self, dt, events):
        # Repetición de teclas solo al escribir; en partida, mantener 1/2/3 gastaría varias bayas
        typing = self.state in (APP_MP_HOST, APP_MP_JOIN, APP_CONFIG)
        if typing != self._key_repeat:
            self._key_repeat = typing
            if typing:
                pygame.key.set_repeat(400, 35)
            else:
                pygame.key.set_repeat()

        # Música del menú en bucle en las pantallas fuera de partida
        if self.state in (APP_MENU, APP_CONFIG, APP_MP_HOST, APP_MP_JOIN, APP_MP_LOBBY):
            audio.musica_menu()
        else:
            audio.parar_musica_menu()

        # Mini menú "¿Deseas salir?": si la partida terminó mientras estaba abierto, se cierra
        if self.salir_abierto and not self._en_plena_partida():
            self._cerrar_salir()
        if self.salir_abierto:
            if self._update_salir(events):
                return
            if self.state == APP_SOLO:
                # Solitario: pausa (no se actualiza el juego) y se callan sirena y "waka"
                audio.sirena(False)
                audio.dejar_de_comer()
                return
            # Multijugador: el servidor no se detiene; el resto sigue jugando y tu
            # Pac-Man sigue en la dirección que llevaba (no se envían teclas)
            if self.state == APP_MP_PLAYING:
                return

        if self.state == APP_MENU:
            self._dt_menu = dt
            self.fondo_menu.update(dt)       # solo corre mientras se ve el menú
            self._update_menu(events)

        elif self.state == APP_CONFIG:
            self._update_config(dt, events)

        elif self.state == APP_SOLO:
            self._update_solo(dt, events)

        elif self.state in (APP_MP_HOST, APP_MP_JOIN):
            self._update_join_screen(dt, events)

        elif self.state == APP_MP_LOBBY:
            self._update_lobby(events)

        elif self.state == APP_MP_PLAYING:
            self._update_multiplayer(dt, events)

    # ── Menú principal ────────────────────────────────────────────────────────

    def _update_menu(self, events):
        for event in events:
            if self.menu_buttons["solo"].handle_event(event):
                self.solo_game = SoloGame()
                self.state     = APP_SOLO

            elif self.menu_buttons["multi"].handle_event(event):
                self.state = APP_MP_JOIN

            elif self.menu_buttons["config"].handle_event(event):
                self.cfg_nombre.text   = self.cfg["nombre"]
                self.cfg_nombre.cursor = len(self.cfg_nombre.text)
                self.state = APP_CONFIG

            elif self.menu_buttons["quit"].handle_event(event):
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    # ── Configuración ─────────────────────────────────────────────────────────

    def _update_config(self, dt, events):
        for event in events:
            # Volumen de la música: se oye el cambio al instante
            if self.cfg_musica.handle_event(event):
                self.cfg["volumen_musica"] = self.cfg_musica.valor
                audio.aplicar_volumenes(self.cfg["volumen_musica"], self.cfg["volumen_efectos"])
            # Volumen de efectos: al soltar la barra suena un efecto de prueba
            r = self.cfg_efectos.handle_event(event)
            if r:
                self.cfg["volumen_efectos"] = self.cfg_efectos.valor
                audio.aplicar_volumenes(self.cfg["volumen_musica"], self.cfg["volumen_efectos"])
                if r == "soltado":
                    audio.probar_efecto()
            if self.cfg_pantalla.handle_event(event):
                self.cfg["pantalla_completa"] = not self.cfg["pantalla_completa"]
                self._set_pantalla_completa(self.cfg["pantalla_completa"])
                self._actualizar_boton_pantalla()
            self.cfg_nombre.handle_event(event)
            if self.cfg_volver.handle_event(event):
                self._salir_config()
                return
        self.cfg_nombre.update(dt)

    def _salir_config(self):
        """Guarda en config.json y vuelve al menú."""
        self.cfg["nombre"] = self.cfg_nombre.text.strip()
        config.guardar(self.cfg)
        self.name_input.text   = self.cfg["nombre"]      # nombre listo al crear/unirse
        self.name_input.cursor = len(self.name_input.text)
        self.cfg_volver.pressed = False
        self.state = APP_MENU

    def _draw_config(self):
        W, H = self.screen.get_width(), self.screen.get_height()
        cx, cy = W // 2, H // 2
        self.screen.fill(DARK_BLUE)

        title = sprites.texto_con_borde(self.font_large, "CONFIGURACIÓN", ORANGE, 3)
        self.screen.blit(title, (cx - title.get_width() // 2, cy - 236))

        def etiqueta(texto, widget):
            img = self.font_medium.render(texto, True, LIGHT_GRAY)
            self.screen.blit(img, (cx - 140 - img.get_width(),
                                   widget.rect.centery - img.get_height() // 2))

        for nombre, barra in (("Música", self.cfg_musica), ("Efectos", self.cfg_efectos)):
            etiqueta(nombre, barra)
            barra.draw(self.screen)
            pct = self.font_medium.render(f"{round(barra.valor * 100)}%", True, WHITE)
            self.screen.blit(pct, (barra.rect.right + 24,
                                   barra.rect.centery - pct.get_height() // 2))

        etiqueta("Pantalla completa", self.cfg_pantalla)
        self.cfg_pantalla.draw(self.screen)

        etiqueta("Nombre", self.cfg_nombre)
        self.cfg_nombre.draw(self.screen)

        self.cfg_volver.draw(self.screen)
        hint = self.font_small.render("Los cambios se guardan al volver (o con ESC)", True, GRAY)
        self.screen.blit(hint, (cx - hint.get_width() // 2, self.cfg_volver.rect.bottom + 20))

    def _draw_menu(self):
        W, H = self.screen.get_width(), self.screen.get_height()
        # Fondo: mini partida automática (Pac-Man comiendo, fantasmas persiguiéndolo)
        self.fondo_menu.draw(self.screen, self._dt_menu)

        # Título (con borde negro para que se lea sobre la animación)
        if getattr(self, "_titulo_menu", None) is None:      # se dibuja una sola vez
            self._titulo_menu = (sprites.texto_con_borde(self.font_title, "PACMAN", YELLOW, 4),
                                 sprites.texto_con_borde(self.font_large, "4 PLAYERS", CYAN, 3))
        t1, t2 = self._titulo_menu
        self.screen.blit(t1, (W // 2 - t1.get_width() // 2, H // 2 - 200))
        self.screen.blit(t2, (W // 2 - t2.get_width() // 2, H // 2 - 140))

        for btn in self.menu_buttons.values():
            btn.draw(self.screen)

        ver = self.font_small.render(f"v{VERSION}", True, GRAY)
        self.screen.blit(ver, (W - ver.get_width() - 10, H - 24))

    # ── Modo solitario ────────────────────────────────────────────────────────

    def _update_solo(self, dt, events):
        keys = pygame.key.get_pressed()
        self.solo_game.handle_input(keys)
        self.solo_game.update(dt)

    def _draw_solo(self):
        self.solo_game.draw(self.screen)

    # ── Pantalla de unión/creación de sala ────────────────────────────────────

    def _update_join_screen(self, dt, events):
        for event in events:
            self.name_input.handle_event(event)
            self.ip_input.handle_event(event)

            if self.host_btn.handle_event(event):
                self._create_room()

            elif self.join_btn.handle_event(event):
                self._join_room()

            elif self.back_btn.handle_event(event):
                self._go_menu()

        self.name_input.update(dt)
        self.ip_input.update(dt)

    def _create_room(self):
        name = self.name_input.text.strip()
        self.server = GameServer(port=DEFAULT_PORT)
        try:
            self.server.start()
        except OSError:
            self.server.stop()
            self.server   = None
            self.mp_error = (f"El puerto {DEFAULT_PORT} ya está en uso: "
                             "cierra la otra sala o el otro juego abierto")
            return

        self.client    = GameClient("127.0.0.1", DEFAULT_PORT)
        self.host_mode = True
        ok = self.client.connect(name)
        if ok:
            self.state    = APP_MP_LOBBY
            self.mp_error = ""
        else:
            self.mp_error = self.client._error_msg
            self.server.stop()
            self.server = None
            self.client = None

    def _join_room(self):
        name = self.name_input.text.strip()
        raw  = self.ip_input.text.strip()
        if not raw:
            self.mp_error = "Ingresa la IP del servidor"
            return

        # Acepta "192.168.1.5" o "192.168.1.5:5555"
        port = DEFAULT_PORT
        if ":" in raw:
            parts = raw.rsplit(":", 1)
            ip = parts[0].strip()
            try:
                port = int(parts[1])
            except ValueError:
                ip = raw          # puerto inválido → usar texto completo como IP
        else:
            ip = raw

        self.client = GameClient(ip, port)
        ok = self.client.connect(name)
        if ok:
            self.state    = APP_MP_LOBBY
            self.mp_error = ""
        else:
            self.mp_error = self.client._error_msg
            self.client   = None

    def _draw_join_screen(self):
        W, H = self.screen.get_width(), self.screen.get_height()
        self.screen.fill(DARK_BLUE)

        title = self.font_large.render("Multijugador LAN", True, CYAN)
        self.screen.blit(title, (W // 2 - title.get_width() // 2, H // 2 - 200))

        lbl_name = self.font_medium.render("Tu nombre:", True, LIGHT_GRAY)
        self.screen.blit(lbl_name, (W // 2 - 190, H // 2 - 148))
        self.name_input.draw(self.screen)

        lbl_ip = self.font_medium.render("IP del servidor (para unirse):", True, LIGHT_GRAY)
        self.screen.blit(lbl_ip, (W // 2 - 190, H // 2 - 78))
        self.ip_input.draw(self.screen)

        self.host_btn.draw(self.screen)
        self.join_btn.draw(self.screen)
        self.back_btn.draw(self.screen)

        my_ip = self.font_small.render(f"Tu IP local: {get_local_ip()}", True, GRAY)
        self.screen.blit(my_ip, (W // 2 - my_ip.get_width() // 2, H // 2 + 150))

        if self.mp_error:
            err = self.font_small.render(self.mp_error, True, RED)
            self.screen.blit(err, (W // 2 - err.get_width() // 2, H // 2 + 180))

    # ── Lobby multijugador ────────────────────────────────────────────────────

    def _update_lobby(self, events):
        if self.client is None:
            self._go_menu()
            return

        # Transición automática al iniciar la partida
        if self.client.state == GameClient.STATE_PLAYING:
            self.state = APP_MP_PLAYING
            return
        if self.client.state == GameClient.STATE_ERROR:
            self.mp_error = self.client._error_msg
            self._disconnect()
            self.state = APP_MP_JOIN
            return

        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self.client.request_start()
            if self.client.can_start and self.start_btn.handle_event(event):
                self.client.request_start()

    def _draw_lobby(self):
        if self.client:
            self.client.draw_lobby(self.screen)
            if self.client.can_start:
                self.start_btn.draw(self.screen)

    # ── Juego multijugador ────────────────────────────────────────────────────

    def _update_multiplayer(self, dt, events):
        if self.client is None:
            self._go_menu()
            return

        if self.client.state == GameClient.STATE_ENDED:
            # Pantalla de resultados; el creador puede lanzar otra partida (ESC se maneja en run)
            for event in events:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    self.client.request_start()
            return
        if self.client.state == GameClient.STATE_ERROR:
            self.mp_error = self.client._error_msg
            self._disconnect()
            self.state = APP_MP_JOIN
            return

        # Input de teclado → servidor
        if self.client.state == GameClient.STATE_PLAYING:
            keys = pygame.key.get_pressed()
            dx, dy   = 0, 0
            use_slot = None

            if keys[pygame.K_w]:   dy = -1
            elif keys[pygame.K_s]: dy =  1
            if keys[pygame.K_a]:   dx = -1
            elif keys[pygame.K_d]: dx =  1
            if dx != 0 and dy != 0:
                dx = 0

            slot_keys = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2}
            for event in events:
                if event.type == pygame.KEYDOWN and event.key in slot_keys:
                    use_slot = slot_keys[event.key]

            # Regla: siendo gigante no se usan bayas (el servidor también lo impide)
            local = self.client.players.get(self.client.local_id)
            if use_slot is not None and local and local.is_giant:
                use_slot = None
                aviso = "¡Siendo gigante no puedes usar bayas!"
                hud = self.client.hud
                if hud and all(n["text"] != aviso for n in hud.notifications):
                    hud.notify(aviso, ORANGE, SOFT_NOTIFY_TIME, soft=True)

            self.client.send_input(dx, dy, use_slot)

    def _draw_multiplayer(self, dt):
        if self.client is None:
            return
        if self.client.state == GameClient.STATE_ENDED:
            self.client.draw_ended(self.screen)
        elif self.client.state == GameClient.STATE_ERROR:
            self.client.draw_error(self.screen)
        else:
            self.screen.fill(DARK_BLUE)
            self.client.draw_game(self.screen, dt)

    # ── Draw principal ────────────────────────────────────────────────────────

    def _draw(self):
        if self.state == APP_MENU:
            self._draw_menu()
        elif self.state == APP_CONFIG:
            self._draw_config()
        elif self.state == APP_SOLO:
            self._draw_solo()
        elif self.state in (APP_MP_HOST, APP_MP_JOIN):
            self._draw_join_screen()
        elif self.state == APP_MP_LOBBY:
            self._draw_lobby()
        elif self.state == APP_MP_PLAYING:
            dt = self.clock.get_time() / 1000.0
            self._draw_multiplayer(dt)
        if self.salir_abierto:
            self._draw_salir()

    # ── Limpieza ──────────────────────────────────────────────────────────────

    def _cleanup(self):
        self._disconnect()


if __name__ == "__main__":
    App().run()
