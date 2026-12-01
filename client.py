"""
Cliente LAN del juego.
Se conecta al servidor, envía inputs del teclado y renderiza el estado recibido.
"""

import socket
import threading
import time
from collections import deque
import pygame
from network import *
from settings import *
from maze import Maze
from player import Player
from ghost import Ghost
from items import ItemManager
from hud import HUD
import sprites
import audio


class GameClient:
    """
    Cliente de partida multijugador LAN.
    Recibe el estado del servidor y lo renderiza en pantalla completa.
    """

    STATE_CONNECTING = "connecting"
    STATE_LOBBY      = "lobby"
    STATE_PLAYING    = "playing"
    STATE_ENDED      = "ended"
    STATE_ERROR      = "error"

    def __init__(self, server_ip, port=DEFAULT_PORT):
        self.server_ip  = server_ip
        # El host se conecta a sí mismo por 127.0.0.1; a los demás hay que mostrarles la IP de la LAN
        self.shared_ip  = (get_local_ip() if server_ip in ("127.0.0.1", "localhost")
                           else server_ip)
        self.port       = port
        self.sock       = None
        self.state      = GameClient.STATE_CONNECTING

        # Identidad
        self.local_id   = None
        self.host_id    = None
        self.player_name = "Jugador"

        # Lobby
        self.lobby_players = []     # [{id, name}]
        self.max_players   = 4

        # Juego
        self.maze         = None
        self.players      = {}      # player_id → Player (shells para render)
        self.ghosts       = []
        self.item_manager = None
        self.hud          = None
        self.match_timer  = float(MATCH_DURATION)

        # Giant berry sync
        self.giant_berry_active      = True
        self.giant_berry_pos         = None
        self.giant_berry_respawn     = 0.0
        self.freeze_active           = False

        # Game over
        self.winner_id   = None
        self.end_reason  = None
        self.final_scores = {}

        # Notificaciones locales
        self._pending_events = []
        self._lock           = threading.Lock()

        # Búfer de lo que llega del servidor: ("state", t_servidor, datos) o
        # ("event", None, datos), en orden. El hilo principal lo va aplicando con un
        # pequeño atraso (INTERPOLACION_RETRASO) para poder deslizar las posiciones.
        self._buffer        = deque()
        self._reloj_offset  = None   # reloj local − reloj del servidor (mínimo observado)
        self._estado_previo = None   # (t, posiciones) del último estado aplicado

        # Teclas: solo se envían si cambian (y cada INPUT_REENVIO por las dudas)
        self._ultimo_input  = None
        self._ultimo_envio  = 0.0

        self._running   = False
        self._error_msg = ""
        self._ate_dot   = False       # tu Pac-Man comió (el sonido se toca en el hilo principal)
        self._stop_eat  = False       # tu Pac-Man entró en una casilla sin bolita
        self._last_tile = None

    # ── Conexión ──────────────────────────────────────────────────────────────

    def connect(self, player_name=""):
        self.player_name = player_name[:20]
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            set_socket_opts(self.sock)
            self.sock.settimeout(5.0)
            self.sock.connect((self.server_ip, self.port))
            self.sock.settimeout(None)
            self._running = True

            recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
            recv_thread.start()

            # Enviar nombre
            send_msg(self.sock, MSG_JOIN, {"name": self.player_name})
            return True
        except (OSError, ConnectionRefusedError) as e:
            self._error_msg = str(e)
            self.state = GameClient.STATE_ERROR
            return False

    def disconnect(self):
        audio.detener_todo()
        self._running = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass

    # ── Recepción de mensajes ─────────────────────────────────────────────────

    def _recv_loop(self):
        while self._running:
            msg = recv_msg(self.sock)
            if msg is None:
                if self.state != GameClient.STATE_ERROR:
                    self._error_msg = "Conexión perdida con el servidor"
                    self.state = GameClient.STATE_ERROR
                break
            self._handle_msg(msg)

    def _handle_msg(self, msg):
        if self.state == GameClient.STATE_ERROR:
            return      # tras un error (p. ej. sala cerrada) se ignora lo que llegue después
        mtype = msg.get("type")
        data  = msg.get("data", {})

        if mtype == MSG_WELCOME:
            self.local_id = data["player_id"]
            self.host_id  = data["host_id"]
            self.state    = GameClient.STATE_LOBBY

        elif mtype == MSG_LOBBY:
            self.lobby_players = data.get("players", [])
            self.host_id       = data.get("host_id", 0)
            self.max_players   = data.get("max_players", 4)

        elif mtype == MSG_GAME_START:
            self._init_game(data)

        elif mtype == MSG_STATE:
            # No se aplica aquí (hilo de red): lo aplica el hilo principal, en orden y
            # con un pequeño atraso, para que el movimiento se vea suave
            llegada = time.perf_counter()
            t_srv   = data.get("t")
            with self._lock:
                if t_srv is not None:
                    muestra = llegada - t_srv
                    if self._reloj_offset is None or muestra < self._reloj_offset:
                        self._reloj_offset = muestra
                    else:
                        # Sube muy despacio: se adapta si la red se pone más lenta
                        self._reloj_offset += (muestra - self._reloj_offset) * 0.01
                self._buffer.append(("state", t_srv, data))

        elif mtype == MSG_EVENT:
            with self._lock:
                # En el mismo búfer que los estados: así suenan junto a lo que se ve
                self._buffer.append(("event", None, data))

        elif mtype == MSG_GAME_OVER:
            self.winner_id    = data.get("winner_id")
            self.end_reason   = data.get("reason")
            self.final_scores = data.get("scores", {})
            self.state        = GameClient.STATE_ENDED

        elif mtype == MSG_PONG:
            pass

        elif mtype == MSG_ERROR:
            self._error_msg = data.get("message", "Error desconocido")
            self.state      = GameClient.STATE_ERROR

    # ── Inicialización de partida ─────────────────────────────────────────────

    def _init_game(self, data):
        num_players = data["num_players"]
        map_index   = data["map_index"]
        spawns      = data["player_spawns"]

        self.maze = Maze(num_players, map_index)

        # Los números pueden tener huecos si alguien salió de la sala entre partidas
        player_ids = data.get("player_ids", list(range(num_players)))
        self.players = {}
        for pid in player_ids:
            spawn = tuple(spawns[pid % len(spawns)])
            self.players[pid] = Player(pid, spawn, self.maze)

        self.ghosts = []
        for i, spawn_tile in enumerate(self.maze.ghost_spawns):
            self.ghosts.append(Ghost(i, spawn_tile, self.maze))

        self.item_manager = ItemManager(self.maze)
        # Oculta hasta que el servidor diga lo contrario (al inicio tarda en aparecer)
        self.item_manager.giant_berry.active = False
        self.hud          = HUD(self.local_id, data["win_xp"])
        self.match_timer  = float(MATCH_DURATION)
        self.sudden_death = False
        self.cuenta_inicio = READY_GO_DURACION     # el servidor la va bajando
        with self._lock:
            self._pending_events = []
            self._buffer.clear()             # nada de la partida anterior
            self._estado_previo = None
        self._ultimo_input = None
        # Este método corre en el hilo de red: el audio se reinicia en el hilo principal
        self._partida_nueva = True
        self.state        = GameClient.STATE_PLAYING

    # ── Aplicar estado del servidor ───────────────────────────────────────────

    def _apply_state(self, state):
        if self.state != GameClient.STATE_PLAYING:
            return

        self.match_timer = state.get("match_timer", self.match_timer)
        self.sudden_death = state.get("sudden_death", False)
        self.cuenta_inicio = state.get("ready", 0.0)

        # Jugadores
        for pdata in state.get("players", []):
            pid = pdata["id"]
            if pid in self.players:
                p = self.players[pid]
                escudos_antes = p.shields
                p.from_dict(pdata)
                # Tu Pac-Man perdió un escudo y sigue vivo → sonido de daño (solo en tu PC).
                # Si murió, no suena: ahí suena el de muerte.
                if pid == self.local_id and p.alive and p.shields < escudos_antes:
                    self._recibio_dano = True

        # Fantasmas
        for gdata in state.get("ghosts", []):
            gid = gdata["id"]
            if gid < len(self.ghosts):
                self.ghosts[gid].from_dict(gdata)

        # Baya gigante
        gb = state.get("giant_berry", {})
        self.giant_berry_active  = gb.get("active", True)
        self.giant_berry_pos     = gb.get("pos")
        self.giant_berry_respawn = gb.get("respawn_timer", 0.0)
        self.item_manager.giant_berry.active        = self.giant_berry_active
        self.item_manager.giant_berry.pos           = (tuple(self.giant_berry_pos)
                                                        if self.giant_berry_pos else None)
        self.item_manager.giant_berry.respawn_timer = self.giant_berry_respawn

        # Cajas de items
        for box_data in state.get("item_boxes", []):
            idx = box_data["index"]
            if idx < len(self.item_manager.item_boxes):
                box = self.item_manager.item_boxes[idx]
                box.active        = box_data["active"]
                box.baya_type     = box_data["baya_type"]
                box.respawn_timer = box_data["respawn_timer"]
                tx = box_data.get("tile_x")
                ty = box_data.get("tile_y")
                if tx is not None and ty is not None:
                    box.tile_x = tx
                    box.tile_y = ty
                    box.px     = tx * TILE_SIZE + TILE_SIZE // 2
                    box.py     = ty * TILE_SIZE + TILE_SIZE // 2

        # Bolitas: lista completa al empezar o al reaparecer; si no, solo las comidas
        if "dots" in state:
            dots_set = set(map(tuple, state["dots"]))
            for r in range(self.maze.rows):
                for c in range(self.maze.cols):
                    tile = self.maze.tile_at(c, r)
                    is_dot = (c, r) in dots_set
                    # TILE_ITEM_BOX: las cajas locales se colocan distinto que en el servidor
                    if is_dot and tile in (TILE_FLOOR, TILE_ITEM_BOX):
                        self.maze.set_tile(c, r, TILE_DOT)
                    elif not is_dot and tile == TILE_DOT:
                        self.maze.set_tile(c, r, TILE_FLOOR)
        # Bolitas que van reapareciendo (2 por segundo desde la mitad de la partida)
        for c, r in state.get("dots_added", []):
            if self.maze.tile_at(c, r) in (TILE_FLOOR, TILE_ITEM_BOX):
                self.maze.set_tile(c, r, TILE_DOT)
        local = self.players.get(self.local_id)
        comio_aqui = False
        for c, r in state.get("dots_eaten", []):
            if self.maze.tile_at(c, r) == TILE_DOT:
                self.maze.set_tile(c, r, TILE_FLOOR)
            # Solo suena tu Pac-Man: la bolita estaba en tu casilla
            if local and (c, r) == (local.tile_x, local.tile_y):
                self._ate_dot = True
                comio_aqui = True
        # Entró en una casilla nueva sin bolita: el "waka" se corta
        if local:
            casilla = (local.tile_x, local.tile_y)
            if casilla != self._last_tile and not comio_aqui:
                self._stop_eat = True
            self._last_tile = casilla

        # Freeze overlay
        self.freeze_active = state.get("freeze_active", False)
        self.item_manager.freeze_active = self.freeze_active
        # Tiempo de hielo restante: para el parpadeo al descongelarse
        freeze_left = state.get("freeze_timer", 0.0)
        self.item_manager.freeze_timer = freeze_left
        for p in self.players.values():
            p.freeze_left = freeze_left
        for g in self.ghosts:
            g.frozen_timer = freeze_left

    # ── Movimiento suave (interpolación) ──────────────────────────────────────

    @staticmethod
    def _posiciones(state):
        """{("p", id) / ("g", id): (px, py)} de un estado del servidor."""
        pos = {}
        for d in state.get("players", []):
            pos[("p", d["id"])] = (d["px"], d["py"])
        for d in state.get("ghosts", []):
            pos[("g", d["id"])] = (d["px"], d["py"])
        return pos

    def _consumir_buffer(self):
        """Hilo principal, en cada fotograma: aplica en orden los estados y eventos cuyo
        momento ya llegó (con INTERPOLACION_RETRASO de atraso) y deja a jugadores y
        fantasmas en una posición intermedia entre el último estado y el siguiente.

        Por qué: el servidor manda 20 estados por segundo y la pantalla dibuja 60; sin
        esto todo avanza a saltitos cada 3 fotogramas. Con el atraso siempre se tiene
        "el siguiente" estado para deslizarse hacia él, aunque la red tenga tirones."""
        listos = []
        with self._lock:
            offset = self._reloj_offset
            render_t = (time.perf_counter() - offset - INTERPOLACION_RETRASO
                        if offset is not None else None)
            estados_en_cola = sum(1 for x in self._buffer if x[0] == "state")
            # Si se acumuló demasiado (el juego estuvo trabado), se aplica todo de una
            # y se vuelve a medir el reloj
            atrasado = estados_en_cola > TICK_RATE
            if atrasado:
                self._reloj_offset = None
            while self._buffer:
                tipo, t_srv, _ = self._buffer[0]
                if (tipo == "state" and not atrasado and render_t is not None
                        and t_srv is not None and t_srv > render_t):
                    break                       # todavía no le toca
                listos.append(self._buffer.popleft())
            siguiente = next((x for x in self._buffer if x[0] == "state"), None)

        for tipo, t_srv, data in listos:
            if tipo == "event":
                self._pending_events.append(data)
            else:
                self._apply_state(data)
                self._estado_previo = (t_srv, self._posiciones(data))

        # Posición intermedia entre el último estado aplicado y el siguiente
        previo = self._estado_previo
        if (previo is None or siguiente is None or render_t is None
                or previo[0] is None or siguiente[1] is None):
            return                              # se queda en la última posición conocida
        t_a, pos_a = previo
        t_b, pos_b = siguiente[1], self._posiciones(siguiente[2])
        if t_b <= t_a:
            return
        alpha = max(0.0, min(1.0, (render_t - t_a) / (t_b - t_a)))
        salto = TILE_SIZE * 1.5     # más que esto = teletransporte (reaparecer, túnel)
        for clave, (ax, ay) in pos_a.items():
            b = pos_b.get(clave)
            if b is None or abs(b[0] - ax) > salto or abs(b[1] - ay) > salto:
                continue
            obj = (self.players.get(clave[1]) if clave[0] == "p"
                   else (self.ghosts[clave[1]] if clave[1] < len(self.ghosts) else None))
            if obj is not None:
                obj.px = ax + (b[0] - ax) * alpha
                obj.py = ay + (b[1] - ay) * alpha

    # ── Envío de inputs ───────────────────────────────────────────────────────

    def send_input(self, dx, dy, use_slot=None):
        if not self._running or self.state != GameClient.STATE_PLAYING:
            return
        # Antes se enviaba en cada fotograma (60 veces/s por jugador). Ahora solo cuando
        # cambia la tecla o se usa una baya, y cada INPUT_REENVIO segundos como respaldo
        # (por ejemplo, si se mantenía una tecla mientras estaba congelado).
        ahora = time.perf_counter()
        if (use_slot is None and (dx, dy) == self._ultimo_input
                and ahora - self._ultimo_envio < INPUT_REENVIO):
            return
        self._ultimo_input = (dx, dy)
        self._ultimo_envio = ahora
        send_msg(self.sock, MSG_INPUT, {
            "dx":       dx,
            "dy":       dy,
            "use_slot": use_slot,
        })

    @property
    def can_start(self):
        """El creador puede iniciar solo si hay suficientes jugadores en la sala."""
        return self.local_id == self.host_id and len(self.lobby_players) >= MIN_PLAYERS

    def request_start(self):
        """Solo el host puede llamar esto para iniciar la partida."""
        if self.can_start:
            send_msg(self.sock, MSG_START)

    # ── Procesamiento de eventos del servidor ─────────────────────────────────

    def _process_events(self):
        # _pending_events ahora solo lo toca el hilo principal (sale del búfer)
        events = self._pending_events[:]
        self._pending_events.clear()

        if self.hud is None:
            return

        for ev in events:
            etype = ev.get("event")

            if etype == EVENT_PLAYER_DIED:
                audio.muerte_pacman()           # lo escuchan todos los jugadores
                pid = ev.get("player_id")
                by  = ev.get("by")
                if pid == self.local_id:
                    self.hud.notify("¡Fuiste eliminado!", RED, 4.0)
                elif by == self.local_id:
                    self.hud.notify(f"¡Eliminaste a P{pid + 1}!", GOLD, 3.0)
                else:
                    killer = f"P{by + 1}" if isinstance(by, int) else "un fantasma"
                    self.hud.notify(f"P{pid + 1} fue eliminado por {killer}", LIGHT_GRAY, 2.0)

            elif etype == EVENT_FREEZE:
                audio.congelar()                  # congela a todos: lo escuchan todos
                if ev.get("by") == self.local_id:
                    self.hud.notify("¡Congelaste a todos!", CELESTE, SOFT_NOTIFY_TIME, soft=True)
                else:
                    self.hud.notify("¡Has sido congelado!", CELESTE, SOFT_NOTIFY_TIME, soft=True)

            elif etype == EVENT_BAYA_USED:
                baya = ev.get("baya")
                if ev.get("by") == self.local_id:
                    if baya == BAYA_INVISIBLE:
                        audio.invisible()         # solo en tu PC: los demás no se enteran
                        self.hud.notify("Eres invisible", PURPLE, SOFT_NOTIFY_TIME, soft=True)
                    elif baya == BAYA_GOD:
                        audio.inmortal()          # solo en tu PC, como el de invisible
                        self.hud.notify("Eres inmortal", GOLD, SOFT_NOTIFY_TIME, soft=True)

            elif etype == EVENT_SUDDEN_DEATH:
                self.hud.muerte_subita()           # letrero grande en todas las PCs

            elif etype == EVENT_GIANT_PRIMERA:
                self.hud.anuncio_baya_gigante()    # solo pasa una vez por partida

            elif etype == EVENT_BAYA_TAKEN:
                if ev.get("by") == self.local_id:     # solo suena en la PC de quien la comió
                    audio.comer_baya()

            elif etype == EVENT_GIANT_TAKEN:
                if ev.get("by") == self.local_id:
                    audio.comer_baya()                # solo en la PC de quien la comió
                    self.hud.notify("¡Cómetelos a todos!", PURPLE, SOFT_NOTIFY_TIME, soft=True)
                else:
                    self.hud.notify("¡Corré, que él viene por ti!", RED, SOFT_NOTIFY_TIME, soft=True)

            elif etype == EVENT_DOTS_RESET:
                self.hud.notify("¡Las bolitas están reapareciendo!", YELLOW, 3.0)

            elif etype == EVENT_GIANT_EATEN:
                audio.comer_fantasma()          # lo escuchan todos los jugadores
                by = ev.get("by")
                if by == self.local_id:
                    self.hud.notify("¡Comiste un fantasma!", PURPLE, 2.0)

    # ── Renderizado ───────────────────────────────────────────────────────────

    def draw_lobby(self, surface):
        surface.fill(DARK_BLUE)
        W, H  = surface.get_width(), surface.get_height()
        font  = sprites.fuente(32)
        small = sprites.fuente(20)
        tiny  = sprites.fuente(16)

        # Todavía conectando: mostrar pantalla de espera simple
        if self.local_id is None or self.host_id is None:
            conn = font.render("Conectando...", True, GRAY)
            surface.blit(conn, (W // 2 - conn.get_width() // 2, H // 2 - 20))
            return

        title = font.render("SALA DE ESPERA", True, YELLOW)
        surface.blit(title, (W // 2 - title.get_width() // 2, 60))

        ip_txt = small.render(f"IP del servidor: {self.shared_ip}:{self.port}", True, GRAY)
        surface.blit(ip_txt, (W // 2 - ip_txt.get_width() // 2, 110))

        for i, p in enumerate(self.lobby_players):
            color = PLAYER_COLORS[p["id"] % len(PLAYER_COLORS)]
            tag   = " (HOST)" if p["id"] == self.host_id else ""
            tag  += " (TÚ)"  if p["id"] == self.local_id else ""
            num   = f"P{p['id'] + 1}"
            label = num if self.player_label(p["id"]) == num else f"{num}  {p['name']}"
            txt   = small.render(f"{label}{tag}", True, color)
            surface.blit(txt, (W // 2 - txt.get_width() // 2, 180 + i * 36))

        waiting = len(self.lobby_players)
        slots   = small.render(f"Jugadores: {waiting} / {self.max_players}", True, LIGHT_GRAY)
        surface.blit(slots, (W // 2 - slots.get_width() // 2, 180 + 4 * 36 + 20))

        if self.can_start:
            hint = font.render("[ENTER] Iniciar partida", True, GREEN)
        elif self.local_id == self.host_id:
            hint = font.render(f"Se necesitan al menos {MIN_PLAYERS} jugadores", True, GRAY)
        else:
            hint = font.render("Esperando al host...", True, GRAY)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - 100))

        controls = tiny.render("Controles: WASD para mover  |  1 / 2 / 3 para usar bayas", True, GRAY)
        surface.blit(controls, (W // 2 - controls.get_width() // 2, H - 50))

    def draw_game(self, surface, dt):
        if self.maze is None:
            return

        # Lo que llegó del servidor se aplica aquí (hilo principal) y suavizado
        self._consumir_buffer()

        local   = self.players.get(self.local_id)
        tile_px = self.maze.tile_px

        if getattr(self, "_partida_nueva", False):
            # Nueva partida: corta la música que quedó de la anterior; la parte 1 empieza de cero
            self._partida_nueva = False
            audio.detener_todo()
            audio.precargar_muerte_subita()   # prepara la parte 2 acelerada en segundo plano
            audio.ready_go()                  # "READY… GO!" en todas las PCs
        en_cuenta = getattr(self, "cuenta_inicio", 0.0) > 0

        if getattr(self, "_recibio_dano", False):
            self._recibio_dano = False
            audio.dano()
        if self._stop_eat:
            self._stop_eat = False
            audio.dejar_de_comer()
        if self._ate_dot:
            self._ate_dot = False
            audio.comer_bolita()
        audio.actualizar()
        # Música de fondo según el reloj de la partida (igual en todas las PCs);
        # durante el "READY… GO!" solo se oye la voz: la música arranca con el GO terminado
        if not en_cuenta:
            audio.musica_partida(self.match_timer, self.sudden_death)
        # Estrella en todas las PCs mientras haya algún jugador gigante
        audio.musica_gigante(any(p.alive and p.is_giant for p in self.players.values()))
        # Sirena en todas las PCs: normal si caminan, de susto si huyen del gigante
        # y ojos mientras algún fantasma comido vuelve a su casa
        audio.sirena(not en_cuenta and any(g.state != Ghost.STATE_FROZEN for g in self.ghosts),
                     any(g.state == Ghost.STATE_FRIGHTENED for g in self.ghosts),
                     any(g.state == Ghost.STATE_EATEN for g in self.ghosts))

        # Animaciones visuales locales: el servidor no envía estos relojes
        for p in self.players.values():
            p.animate(dt)
        for g in self.ghosts:
            g.anim_timer += dt
        self.item_manager.giant_berry.anim_timer += dt
        for box in self.item_manager.item_boxes:
            box.anim_timer += dt

        # Cámara centrada en el jugador local (en coordenadas tile_px)
        cam_x, cam_y = self._calc_camera(surface, local)

        # Mapa
        self.maze.draw(surface, cam_x, cam_y)

        # Items
        self.item_manager.draw(surface, cam_x, cam_y, tile_px=tile_px)

        # Fantasmas
        for g in self.ghosts:
            g.draw(surface, cam_x, cam_y, tile_px=tile_px)

        # Jugadores (el invisible no se ve en pantallas ajenas)
        for p in self.players.values():
            is_local = (p.id == self.local_id)
            p.draw(surface, cam_x, cam_y, is_local=is_local, tile_px=tile_px)

        # HUD
        self._process_events()
        if self.hud:
            self.hud.update(dt)
            self.hud.en_muerte_subita = self.sudden_death
            # Dónde está tu Pac-Man en pantalla: los cuadros de abajo se aclaran si los tapa
            foco = None
            if local and local.alive:
                esc = tile_px / TILE_SIZE
                tam = round(tile_px * (GIANT_DRAW_SCALE if local.is_giant else 1))
                foco = pygame.Rect(0, 0, tam, tam)
                foco.center = (int(local.px * esc) - cam_x, int(local.py * esc) - cam_y)
            self.hud.foco = foco
            self.hud.draw(surface, list(self.players.values()),
                          self.match_timer, self.item_manager)
        if en_cuenta:
            sprites.dibujar_ready_go(surface, READY_GO_DURACION - self.cuenta_inicio)

    def player_label(self, pid):
        for p in self.lobby_players:
            if p["id"] == pid and p.get("name"):
                return p["name"]
        return f"P{pid + 1}"

    def draw_ended(self, surface):
        audio.fin_de_partida()      # se callan los efectos; la música sigue, más baja
        surface.fill(DARK_BLUE)
        W, H  = surface.get_width(), surface.get_height()
        font  = sprites.fuente(48)
        med   = sprites.fuente(28)
        small = sprites.fuente(20)

        reason_map = {
            REASON_LAST_STANDING: "¡Último sobreviviente!",
            REASON_XP_WIN:        "¡Objetivo de XP alcanzado!",
            REASON_TIMEOUT:       "¡Tiempo agotado!",
            REASON_SUDDEN_DEATH:  "¡Sobrevivió a la muerte súbita!",
        }
        reason_txt = reason_map.get(self.end_reason, "Partida terminada")

        if self.winner_id == self.local_id:
            msg   = "¡GANASTE!"
            color = GOLD
        else:
            msg   = (f"Ganó {self.player_label(self.winner_id)}"
                     if self.winner_id is not None else "Empate")
            color = RED

        title = font.render(msg, True, color)
        surface.blit(title, (W // 2 - title.get_width() // 2, H // 2 - 120))

        reason = med.render(reason_txt, True, LIGHT_GRAY)
        surface.blit(reason, (W // 2 - reason.get_width() // 2, H // 2 - 60))

        # Tabla de puntuaciones final
        sorted_scores = sorted(self.final_scores.items(),
                               key=lambda x: x[1], reverse=True)
        for i, (pid_str, xp) in enumerate(sorted_scores):
            pid  = int(pid_str)
            col  = PLAYER_COLORS[pid % len(PLAYER_COLORS)]
            line = sprites.texto_con_numero(small, f"{self.player_label(pid)}  —", xp, "XP", col, 3)
            surface.blit(line, (W // 2 - line.get_width() // 2, H // 2 + i * 32))

        if self.local_id == self.host_id:
            if self.can_start:
                again = med.render("[ENTER] Jugar de nuevo", True, GREEN)
            else:
                again = med.render("Esperando más jugadores...", True, LIGHT_GRAY)
            leave = small.render("[ESC] Cerrar sala", True, GRAY)
        else:
            again = med.render("Esperando al creador...", True, LIGHT_GRAY)
            leave = small.render("[ESC] Salir de la sala", True, GRAY)
        surface.blit(again, (W // 2 - again.get_width() // 2, H - 110))
        surface.blit(leave, (W // 2 - leave.get_width() // 2, H - 60))

    def draw_error(self, surface):
        surface.fill(BLACK)
        W, H = surface.get_width(), surface.get_height()
        font = sprites.fuente(24)
        txt  = font.render(f"Error: {self._error_msg}", True, RED)
        surface.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 20))
        hint = font.render("[ESC] Volver al menú", True, GRAY)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H // 2 + 30))

    # ── Cámara ────────────────────────────────────────────────────────────────

    def _calc_camera(self, surface, local_player):
        W, H    = surface.get_width(), surface.get_height()
        tile_px = self.maze.tile_px
        scale   = tile_px / TILE_SIZE
        map_w   = self.maze.cols * tile_px
        map_h   = self.maze.rows * tile_px

        # Horizontal: centrar si el mapa cabe en pantalla
        if map_w <= W:
            cam_x = -((W - map_w) // 2)
        else:
            if local_player and local_player.alive:
                cam_x = int(local_player.px * scale) - W // 2
            else:
                cam_x = map_w // 2 - W // 2
            cam_x = max(0, min(cam_x, map_w - W))

        # Vertical: centrar si el mapa cabe en pantalla
        if map_h <= H:
            cam_y = -((H - map_h) // 2)
        else:
            if local_player and local_player.alive:
                cam_y = int(local_player.py * scale) - H // 2
            else:
                cam_y = map_h // 2 - H // 2
            cam_y = max(0, min(cam_y, map_h - H))

        return cam_x, cam_y
