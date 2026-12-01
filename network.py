"""
Protocolo de mensajes para comunicación cliente-servidor LAN.
Todos los mensajes son dicts serializados con JSON sobre TCP.
"""

import json
import socket
import struct

# ── Tipos de mensaje ──────────────────────────────────────────────────────────

# Cliente → Servidor
MSG_JOIN        = "join"        # {name}
MSG_INPUT       = "input"       # {dx, dy, use_slot} (use_slot: 0/1/2 o None)
MSG_READY       = "ready"       # host indica que todos pueden iniciar
MSG_START       = "start"       # host inicia la partida

# Servidor → Cliente
MSG_WELCOME     = "welcome"     # {player_id, num_players}
MSG_LOBBY       = "lobby"       # {players: [{id, name}], host_id}
MSG_GAME_START  = "game_start"  # {map_index, num_players, player_spawns}
MSG_STATE       = "state"       # estado completo del juego
MSG_EVENT       = "event"       # evento puntual (muerte, baya, etc.)
MSG_GAME_OVER   = "game_over"   # {winner_id, reason, scores}
MSG_ERROR       = "error"       # {message}
MSG_PING        = "ping"
MSG_PONG        = "pong"

# Razones de game over
REASON_LAST_STANDING = "last_standing"
REASON_XP_WIN        = "xp_win"
REASON_TIMEOUT       = "timeout"
REASON_SUDDEN_DEATH  = "sudden_death"   # último vivo tras la muerte súbita

# Eventos
EVENT_PLAYER_DIED    = "player_died"
EVENT_GIANT_EATEN    = "giant_eaten"
EVENT_GIANT_TAKEN    = "giant_taken"   # alguien comió la baya gigante
EVENT_BAYA_TAKEN     = "baya_taken"    # alguien comió una baya de inventario
EVENT_DOTS_RESET     = "dots_reset"
EVENT_BAYA_USED      = "baya_used"
EVENT_FREEZE         = "freeze"
EVENT_SUDDEN_DEATH   = "sudden_death"   # se acabó el tiempo: empieza la muerte súbita
EVENT_GIANT_PRIMERA  = "giant_primera"  # la baya gigante apareció por primera vez


# ── Funciones de envío/recepción con framing ──────────────────────────────────
# Protocolo: 4 bytes (big-endian uint32) = longitud del payload JSON

def encode_msg(msg_type, data=None):
    """Convierte un mensaje en bytes listos para enviar (largo + JSON).
    Sirve para codificar una sola vez lo que se manda a varios jugadores."""
    # separators sin espacios: el JSON pesa ~15 % menos
    payload = json.dumps({"type": msg_type, "data": data or {}},
                         separators=(",", ":")).encode("utf-8")
    return struct.pack(">I", len(payload)) + payload


def send_msg(sock, msg_type, data=None):
    """Serializa y envía un mensaje por el socket."""
    try:
        sock.sendall(encode_msg(msg_type, data))
        return True
    except (OSError, BrokenPipeError):
        return False


def recv_msg(sock):
    """
    Lee un mensaje completo del socket.
    Retorna el dict del mensaje o None si la conexión cerró.
    """
    try:
        raw_len = _recv_exact(sock, 4)
        if raw_len is None:
            return None
        length  = struct.unpack(">I", raw_len)[0]
        if length > 1_000_000:          # límite de seguridad: 1 MB
            return None
        raw_data = _recv_exact(sock, length)
        if raw_data is None:
            return None
        return json.loads(raw_data.decode("utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _recv_exact(sock, n):
    """Lee exactamente n bytes del socket (directo en un búfer, sin ir pegando trozos)."""
    buf   = bytearray(n)
    vista = memoryview(buf)
    leidos = 0
    while leidos < n:
        try:
            k = sock.recv_into(vista[leidos:], n - leidos)
        except OSError:
            return None
        if not k:
            return None
        leidos += k
    return bytes(buf)


def set_socket_opts(sock):
    """Opciones estándar para todos los sockets del juego."""
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


def set_listen_opts(sock):
    """Impide que dos servidores escuchen en el mismo puerto a la vez."""
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        # En Windows, SO_REUSEADDR permite duplicar el puerto; esta opción lo bloquea
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)


def get_local_ip():
    """Retorna la IP local de la máquina para compartir con otros jugadores."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"
