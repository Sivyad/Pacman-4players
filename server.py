"""
Servidor LAN del juego.
El host ejecuta este servidor en su máquina; los demás se conectan como clientes.
El servidor es la única fuente de verdad del estado del juego.
"""

import socket
import threading
import time
import random
import queue
from network import *
from settings import *
from maze import Maze
from player import Player
from ghost import Ghost
from items import ItemManager


# Mensajes pendientes por jugador antes de darlo por colgado (~20 s de partida)
MAX_COLA_ENVIO = 400


class ClientSession:
    """Representa la conexión de un cliente al servidor.

    Cada jugador tiene su propio hilo de envío con una cola: el bucle del juego solo deja
    los mensajes en la cola y sigue. Así, si la conexión de un jugador va lenta (WiFi
    débil, ventana arrastrada…), no frena la partida de los demás."""

    def __init__(self, conn, addr, player_id):
        self.conn      = conn
        self.addr      = addr
        self.player_id = player_id
        self.name      = f"P{player_id + 1}"
        self.alive     = True
        self.desconectado = False   # ya se procesó su salida (evita hacerlo dos veces)
        self._cerrando = False      # ya se pidió cerrar (no se vuelve a cerrar encima)
        self._cola     = queue.Queue()
        self._hilo     = threading.Thread(target=self._enviar_loop, daemon=True)
        self._hilo.start()

    def send(self, msg_type, data=None):
        return self.send_raw(encode_msg(msg_type, data))

    def send_raw(self, paquete):
        """Deja un mensaje ya codificado en la cola. False si el jugador ya no está."""
        if not self.alive:
            return False
        if self._cola.qsize() > MAX_COLA_ENVIO:
            # Hace mucho que no recibe nada: se lo desconecta para no acumular memoria
            self.close()
            return False
        self._cola.put(paquete)
        return True

    def _enviar_loop(self):
        while True:
            paquete = self._cola.get()
            if paquete is None:                 # señal de cierre (tras enviar lo pendiente)
                break
            try:
                self.conn.sendall(paquete)
            except OSError:
                self.alive = False
                break
        self._cerrar_socket()

    def _cerrar_socket(self):
        try:
            self.conn.shutdown(socket.SHUT_RDWR)   # despierta al hilo que espera recibir
        except OSError:
            pass
        try:
            self.conn.close()
        except OSError:
            pass

    def close(self, esperar_envio=False):
        """Cierra la conexión. Con esperar_envio=True primero se manda lo que quedó en
        la cola (p. ej. el aviso "El creador cerró la sala")."""
        # Solo la primera vez: si ya se pidió cerrar "después de enviar lo pendiente",
        # un segundo cierre no debe cortar la conexión antes de que salga ese aviso
        if self._cerrando:
            return
        self._cerrando = True
        self.alive = False
        if not esperar_envio:
            self._cerrar_socket()
        self._cola.put(None)

    def esperar_cierre(self, timeout):
        self._hilo.join(timeout)


class GameServer:
    """
    Servidor de partida multijugador LAN.
    Gestiona lobby, estado del juego y sincronización con clientes.
    """

    # Estados del servidor
    STATE_LOBBY   = "lobby"
    STATE_PLAYING = "playing"
    STATE_ENDED   = "ended"

    def __init__(self, host_ip="0.0.0.0", port=DEFAULT_PORT, max_players=4):
        self.host_ip     = host_ip
        self.port        = port
        self.max_players = max_players

        self.server_sock = None
        self.clients     = {}       # player_id → ClientSession
        self.state       = GameServer.STATE_LOBBY
        self.host_id     = 0        # el primer jugador (quien crea la sala) es el host

        # Estado del juego (inicializado al empezar)
        self.maze        = None
        self.players     = {}       # player_id → Player
        self.ghosts      = []
        self.item_manager = None

        self.match_timer  = float(MATCH_DURATION)
        self.half_time_triggered = False
        self.win_xp       = 0

        # Bolitas: lista completa solo al empezar o al reaparecer; si no, solo las comidas
        self._send_all_dots = False
        self._dots_eaten    = []
        self._dots_added    = []
        self._dots_queue    = []
        self._dots_spawn_acc = 0.0
        self.sudden_death   = False
        self.map_index    = 0
        self.num_players  = 0

        self._lock        = threading.Lock()
        self._running     = False
        self._game_number = 0       # cada partida nueva invalida el bucle de la anterior
        self._pending_end = None    # [ganador, motivo, segundos] mientras se ve la última muerte
        self._pausa_comer = 0.0     # segundos de pausa que quedan tras comerse un fantasma
        self._cuenta_inicio = 0.0   # segundos que quedan del "READY… GO!"
        self._tick_rate   = TICK_RATE

        # Inputs pendientes por procesar
        self._inputs      = {}      # player_id → {dx, dy, use_slot}

    # ── Inicio del servidor ───────────────────────────────────────────────────

    def start(self):
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        set_listen_opts(self.server_sock)
        self.server_sock.bind((self.host_ip, self.port))
        self.server_sock.listen(self.max_players)
        self._running = True
        print(f"[Servidor] Escuchando en {get_local_ip()}:{self.port}")

        accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        accept_thread.start()

    def stop(self):
        self._running = False
        sesiones = list(self.clients.values())
        for c in sesiones:
            c.send(MSG_ERROR, {"message": "El creador cerró la sala"})
            c.close(esperar_envio=True)
        # Dar un momento a que el aviso salga antes de que se cierre el juego del host
        limite = time.time() + 0.5
        for c in sesiones:
            c.esperar_cierre(max(0.0, limite - time.time()))
        if self.server_sock:
            try:
                self.server_sock.close()
            except OSError:
                pass

    # ── Aceptar conexiones ────────────────────────────────────────────────────

    def _accept_loop(self):
        while self._running:
            try:
                conn, addr = self.server_sock.accept()
            except OSError:
                break
            set_socket_opts(conn)

            with self._lock:
                reject = None
                if self.state == GameServer.STATE_PLAYING:
                    reject = "Hay una partida en curso, espera a que termine"
                elif len(self.clients) >= self.max_players:
                    reject = "La sala está llena"
                if reject:
                    send_msg(conn, MSG_ERROR, {"message": reject})
                    conn.close()
                    continue

                pid = next(i for i in range(self.max_players) if i not in self.clients)
                session = ClientSession(conn, addr, pid)
                self.clients[pid] = session

            print(f"[Servidor] Jugador {pid} conectado desde {addr}")
            session.send(MSG_WELCOME, {"player_id": pid, "host_id": self.host_id})
            self._broadcast_lobby()

            t = threading.Thread(target=self._client_loop,
                                 args=(session,), daemon=True)
            t.start()

    def _broadcast_lobby(self):
        lobby_data = {
            "players": [
                {"id": c.player_id, "name": c.name}
                for c in sorted(list(self.clients.values()), key=lambda c: c.player_id)
            ],
            "host_id":    self.host_id,
            "max_players": self.max_players,
        }
        self._broadcast(MSG_LOBBY, lobby_data)

    # ── Loop de cliente ───────────────────────────────────────────────────────

    def _client_loop(self, session):
        while session.alive and self._running:
            msg = recv_msg(session.conn)
            if msg is None:
                break
            self._handle_message(session, msg)
        # Toda salida pasa por aquí: se cortó la conexión o se cerró su envío
        self._handle_disconnect(session)

    def _handle_message(self, session, msg):
        mtype = msg.get("type")
        data  = msg.get("data", {})

        if mtype == MSG_JOIN:
            name = str(data.get("name") or "").strip()[:20]
            if name:
                session.name = name
            self._broadcast_lobby()

        elif mtype == MSG_START:
            if (session.player_id == self.host_id and
                    self.state in (GameServer.STATE_LOBBY, GameServer.STATE_ENDED) and
                    len(self.clients) >= MIN_PLAYERS):
                self._start_game()

        elif mtype == MSG_INPUT:
            if self.state == GameServer.STATE_PLAYING:
                with self._lock:
                    use_slot = data.get("use_slot")
                    if use_slot is None:
                        pending = self._inputs.get(session.player_id)
                        if pending:
                            use_slot = pending.get("use_slot")
                    self._inputs[session.player_id] = {
                        "dx":       int(data.get("dx", 0)),
                        "dy":       int(data.get("dy", 0)),
                        "use_slot": use_slot,
                    }

        elif mtype == MSG_PING:
            session.send(MSG_PONG)

    def _handle_disconnect(self, session):
        with self._lock:
            if session.desconectado:
                return                  # ya se procesó (pudo detectarse en dos hilos)
            session.desconectado = True
        if not self._running:
            return                      # la sala se está cerrando: stop() se encarga
        print(f"[Servidor] Jugador {session.player_id} desconectado")
        session.close()
        with self._lock:
            if self.clients.get(session.player_id) is session:
                del self.clients[session.player_id]
            if self.state == GameServer.STATE_PLAYING:
                p = self.players.get(session.player_id)
                if p:
                    p.alive = False
                self._check_win_condition()

        if self.state != GameServer.STATE_PLAYING:
            self._broadcast_lobby()

    # ── Inicio de partida ─────────────────────────────────────────────────────

    def _start_game(self):
        self._game_number += 1
        self._inputs     = {}
        self._pending_end = None
        self._pausa_comer = 0.0
        self._cuenta_inicio = READY_GO_DURACION   # "READY… GO!": nada se mueve hasta que termine
        self.num_players = len(self.clients)
        self.map_index   = 0           # siempre usa el template clásico estilo Pacman
        self.maze        = Maze(self.num_players, self.map_index)

        # Crear jugadores
        self.players = {}
        for pid, session in self.clients.items():
            spawn = self.maze.player_spawns[pid % len(self.maze.player_spawns)]
            self.players[pid] = Player(pid, spawn, self.maze)

        # Crear fantasmas
        self.ghosts = []
        for i, spawn in enumerate(self.maze.ghost_spawns):
            self.ghosts.append(Ghost(i, spawn, self.maze))

        self.item_manager      = ItemManager(self.maze)
        self.item_manager.giant_berry.retrasar_primera_aparicion(GIANT_PRIMERA_APARICION)
        self.match_timer       = float(MATCH_DURATION)
        self.half_time_triggered = False

        # Meta fija para toda la partida: una fracción del XP del mapa según cuántos
        # juegan (WIN_XP_FRACCION), pensada para que ganar por puntaje pase la mitad
        map_xp      = len(self.maze.dot_positions) * DOT_XP
        fraccion    = WIN_XP_FRACCION.get(self.num_players, 1 / self.num_players + 0.25)
        self.win_xp = int(round(map_xp * fraccion, -1))
        self._send_all_dots = True
        self._dots_eaten    = []
        self.sudden_death   = False
        self._dots_added    = []     # bolitas que reaparecieron desde el último envío
        self._dots_queue    = []     # bolitas que faltan reaparecer
        self._dots_spawn_acc = 0.0
        self.state  = GameServer.STATE_PLAYING

        # Comunicar inicio a todos los clientes
        start_data = {
            "map_index":    self.map_index,
            "num_players":  self.num_players,
            "player_spawns": self.maze.player_spawns,
            "player_ids":   sorted(self.players),
            "win_xp":       self.win_xp,
        }
        self._broadcast(MSG_GAME_START, start_data)
        print(f"[Servidor] Partida iniciada con {self.num_players} jugadores "
              f"(meta {self.win_xp} XP de {map_xp} en el mapa)")

        # Iniciar loop de juego
        game_thread = threading.Thread(target=self._game_loop,
                                       args=(self._game_number,), daemon=True)
        game_thread.start()

    # ── Loop de juego ─────────────────────────────────────────────────────────

    def _game_loop(self, game_number):
        tick_interval = 1.0 / self._tick_rate
        last_time     = time.time()

        while (self._running and self.state == GameServer.STATE_PLAYING
               and self._game_number == game_number):
            now = time.time()
            dt  = now - last_time
            last_time = now

            with self._lock:
                if self._pending_end is not None:
                    # Juego en pausa mientras se ve la muerte del último eliminado
                    self._inputs.clear()
                    self._pending_end[2] -= dt
                    if self._pending_end[2] <= 0:
                        winner, reason, _ = self._pending_end
                        self._end_game(winner, reason)
                elif self._cuenta_inicio > 0:
                    # "READY… GO!" del inicio: no corre el reloj ni se mueve nadie.
                    # Las teclas no se borran: la dirección elegida se aplica al arrancar.
                    self._cuenta_inicio -= dt
                elif self._pausa_comer > 0:
                    # Pausa al comerse un fantasma: no se mueve nada ni corre ningún
                    # cronómetro. Las teclas no se borran: se aplican al reanudar.
                    self._pausa_comer -= dt
                else:
                    self._process_inputs()
                    self._update(dt)
                    self._check_win_condition()
                state_snapshot = self._build_state()

            self._broadcast(MSG_STATE, state_snapshot)

            elapsed = time.time() - now
            sleep   = tick_interval - elapsed
            if sleep > 0:
                time.sleep(sleep)

    def _process_inputs(self):
        for pid, inp in self._inputs.items():
            p = self.players.get(pid)
            if p and p.alive and not p.is_frozen:
                p.set_direction(inp["dx"], inp["dy"])
                slot = inp.get("use_slot")
                if slot is not None:
                    baya = p.use_item(slot)
                    if baya == BAYA_ICE:
                        self.item_manager.activate_freeze(
                            BAYA_ICE_DURATION, p,
                            list(self.players.values()), self.ghosts
                        )
                        self._broadcast_event(EVENT_FREEZE, {"by": pid})
                    elif baya:
                        self._broadcast_event(EVENT_BAYA_USED, {"by": pid, "baya": baya})
        self._inputs.clear()

    def _update(self, dt):
        if not self.sudden_death:            # en muerte súbita el reloj queda en 0:00
            self.match_timer = max(0.0, self.match_timer - dt)
        self._aplicar_aumento_velocidad()

        # Actualizar jugadores
        for p in self.players.values():
            p.update(dt)

        # Actualizar fantasmas
        alive_players = [p for p in self.players.values() if p.alive]
        for g in self.ghosts:
            g.update(dt, alive_players, self.ghosts)

        # Mientras haya un gigante, los fantasmas que se regeneran vuelven asustados
        # (azules) por el tiempo que le queda al gigante, para que se vea que son comestibles
        giant_left = max((p.giant_timer for p in alive_players if p.is_giant), default=0.0)
        if giant_left > 0:
            for g in self.ghosts:
                if g.state in (Ghost.STATE_CHASE, Ghost.STATE_SCATTER):
                    g.frighten(giant_left)

        # Actualizar items
        self.item_manager.update(dt, list(self.players.values()), self.ghosts)
        if self.item_manager.giant_berry.aparecio_primera:
            # Primera aparición de la partida: todos ven "¡Ve por la baya gigante!"
            self.item_manager.giant_berry.aparecio_primera = False
            self._broadcast_event(EVENT_GIANT_PRIMERA, {})
        if self.item_manager.giant_taken_by is not None:
            self._broadcast_event(EVENT_GIANT_TAKEN, {"by": self.item_manager.giant_taken_by})
            self.item_manager.giant_taken_by = None
        for pid in self.item_manager.bayas_comidas_por:
            self._broadcast_event(EVENT_BAYA_TAKEN, {"by": pid})
        self.item_manager.bayas_comidas_por.clear()

        # Colisiones fantasma → jugador
        for g in self.ghosts:
            for p in self.players.values():
                if g.check_player_collision(p):
                    died = p.take_damage(instant_kill=False)
                    if died:
                        self._broadcast_event(EVENT_PLAYER_DIED, {"player_id": p.id, "by": "ghost"})

        # Colisiones jugador gigante → jugadores/fantasmas
        for attacker in self.players.values():
            if not attacker.is_giant or not attacker.alive:
                continue
            # vs otros jugadores
            for victim in self.players.values():
                if victim.id == attacker.id or not victim.alive:
                    continue
                import math
                dist = math.hypot(attacker.px - victim.px, attacker.py - victim.py)
                if dist < attacker.radius + victim.radius - 4:
                    died = victim.take_damage(instant_kill=True)
                    if died:
                        self._broadcast_event(EVENT_PLAYER_DIED,
                                              {"player_id": victim.id, "by": attacker.id})
            # vs fantasmas
            for g in self.ghosts:
                if g.state == Ghost.STATE_EATEN:
                    continue
                import math
                dist = math.hypot(attacker.px - g.px, attacker.py - g.py)
                if dist < attacker.radius + g.radius - 4:
                    g.get_eaten()
                    self._broadcast_event(EVENT_GIANT_EATEN, {"ghost_id": g.id, "by": attacker.id})
                    # Si se come dos en el mismo instante, es una sola pausa
                    self._pausa_comer = PAUSA_COMER_FANTASMA_MULTI

        # Recolección de bolitas
        for p in self.players.values():
            if not p.alive:
                continue
            tc, tr = p.tile_x, p.tile_y
            if self.maze.tile_at(tc, tr) == TILE_DOT:
                self.maze.set_tile(tc, tr, TILE_FLOOR)
                self._dots_eaten.append([tc, tr])
                p.xp += DOT_XP

        # Mitad de partida: las bolitas comidas vuelven poco a poco (DOTS_RESPAWN_PER_SEC),
        # en orden aleatorio por todo el mapa
        if (not self.half_time_triggered and
                self.match_timer <= HALF_TIME):
            self.half_time_triggered = True
            self._dots_queue = [p for p in self.maze.dot_positions
                                if self.maze.tile_at(*p) != TILE_DOT]
            random.shuffle(self._dots_queue)
            self._dots_spawn_acc = 0.0
            self._broadcast_event(EVENT_DOTS_RESET, {})

        if self._dots_queue:
            self._dots_spawn_acc += dt * DOTS_RESPAWN_PER_SEC
            while self._dots_spawn_acc >= 1 and self._dots_queue:
                self._dots_spawn_acc -= 1
                c, r = self._dots_queue.pop()
                if self.maze.tile_at(c, r) == TILE_FLOOR:
                    self.maze.set_tile(c, r, TILE_DOT)
                    self._dots_added.append([c, r])

    def factor_velocidad(self):
        """1.0 al inicio y sube en línea recta (+30 % cada 90 s) hasta el reloj 1:00.
        Como depende del reloj de la partida, durante las pausas tampoco sube."""
        transcurrido = MATCH_DURATION - self.match_timer
        tope         = MATCH_DURATION - AUMENTO_VEL_HASTA_RELOJ
        transcurrido = max(0.0, min(transcurrido, tope))
        return 1.0 + AUMENTO_VEL_POR_TRAMO * transcurrido / AUMENTO_VEL_TRAMO_SEG

    def _aplicar_aumento_velocidad(self):
        f = self.factor_velocidad() if AUMENTO_VELOCIDAD else 1.0
        vel_jugador = PLAYER_SPEED * TILE_SIZE * f
        for p in self.players.values():
            p.speed = vel_jugador
        for g in self.ghosts:
            if self.sudden_death:
                # Muerte súbita: los fantasmas son un poco más rápidos que los jugadores
                g.speed = vel_jugador * MUERTE_SUBITA_FANTASMAS
            else:
                g.speed = GHOST_SPEED * TILE_SIZE * f
            g.eaten_speed = g.speed * 2.5      # los ojos siguen siendo 2.5 veces más rápidos

    def _check_win_condition(self):
        if self.state != GameServer.STATE_PLAYING:
            return

        alive = [p for p in self.players.values() if p.alive]

        if self._pending_end is not None:
            return

        # Un solo sobreviviente: se anuncia tras la animación de muerte del último eliminado
        if len(alive) <= 1:
            winner = alive[0].id if alive else None
            reason = REASON_SUDDEN_DEATH if self.sudden_death else REASON_LAST_STANDING
            self._pending_end = [winner, reason, LAST_DEATH_DELAY]
            return

        # En muerte súbita solo se gana sobreviviendo
        if self.sudden_death:
            return

        # Alguien alcanzó la meta de XP
        for p in self.players.values():
            if p.xp >= self.win_xp:
                self._end_game(p.id, REASON_XP_WIN)
                return

        # Tiempo agotado: nadie ganó → muerte súbita (gana el último que quede vivo)
        if self.match_timer <= 0:
            self._start_sudden_death()

    def _start_sudden_death(self):
        self.sudden_death = True
        self.match_timer  = 0.0
        # Ya no hay bolitas de experiencia (ni reaparecen)
        for c, r in self.maze.dot_positions:
            if self.maze.tile_at(c, r) == TILE_DOT:
                self.maze.set_tile(c, r, TILE_FLOOR)
        self._dots_queue     = []
        self._send_all_dots  = True
        self._broadcast_event(EVENT_SUDDEN_DEATH, {})
        print("[Servidor] ¡Muerte súbita!")

    def _end_game(self, winner_id, reason):
        self.state = GameServer.STATE_ENDED
        scores = {str(pid): p.xp for pid, p in self.players.items()}
        self._broadcast(MSG_GAME_OVER, {
            "winner_id": winner_id,
            "reason":    reason,
            "scores":    scores,
        })
        print(f"[Servidor] Partida terminada. Ganador: P{winner_id} — {reason}")

    # ── Estado del juego para enviar a clientes ───────────────────────────────

    def _build_state(self):
        state = self._build_base_state()
        if self._send_all_dots:
            state["dots"] = self._encode_dots()
            self._send_all_dots = False
            self._dots_eaten    = []
            self._dots_added    = []
        else:
            if self._dots_added:            # reaparecieron (antes que las comidas)
                state["dots_added"] = self._dots_added
                self._dots_added    = []
            if self._dots_eaten:
                state["dots_eaten"] = self._dots_eaten
                self._dots_eaten    = []
        return state

    def _build_base_state(self):
        return {
            # Momento (reloj del servidor) de este estado: el cliente lo usa para
            # deslizar suavemente a jugadores y fantasmas entre un estado y el siguiente
            "t":           round(time.perf_counter(), 4),
            "match_timer": round(self.match_timer, 2),
            "sudden_death": self.sudden_death,
            "ready": round(max(0.0, self._cuenta_inicio), 2),
            "players": [p.to_dict() for p in self.players.values()],
            "ghosts":  [g.to_dict() for g in self.ghosts],
            "giant_berry": {
                "active": self.item_manager.giant_berry.active,
                "pos":    self.item_manager.giant_berry.pos,
                "respawn_timer": round(self.item_manager.giant_berry_respawn_time(), 1),
            },
            "item_boxes": [
                {
                    "index":        i,
                    "active":       box.active,
                    "baya_type":    box.baya_type,
                    "respawn_timer": round(box.respawn_timer, 1),
                    "tile_x":       box.tile_x,
                    "tile_y":       box.tile_y,
                }
                for i, box in enumerate(self.item_manager.item_boxes)
            ],
            "freeze_active": self.item_manager.freeze_active,
            "freeze_timer":  round(self.item_manager.freeze_timer, 2),
        }

    def _encode_dots(self):
        """Codifica las posiciones de bolitas activas como lista de [c, r]."""
        dots = []
        for r in range(self.maze.rows):
            for c in range(self.maze.cols):
                if self.maze.tile_at(c, r) == TILE_DOT:
                    dots.append([c, r])
        return dots

    def _broadcast_event(self, event_type, data):
        self._broadcast(MSG_EVENT, {"event": event_type, **data})

    # ── Broadcast ─────────────────────────────────────────────────────────────

    def _broadcast(self, msg_type, data=None):
        # Se codifica una sola vez para todos (antes se convertía a JSON por cada jugador)
        paquete = encode_msg(msg_type, data)
        # list(): otro hilo puede quitar un cliente (desconexión) mientras se envía
        for session in list(self.clients.values()):
            # Si no se pudo (el jugador ya se está yendo, o se colgó y send_raw lo cerró),
            # no se hace nada más aquí: el hilo que recibe de ese jugador detecta la salida
            # y la procesa. (Llamar a _handle_disconnect desde aquí podría trabar el
            # servidor, porque esto a veces corre con self._lock tomado.)
            session.send_raw(paquete)
