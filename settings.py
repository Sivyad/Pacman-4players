# ── Pantalla ──────────────────────────────────────────────────────────────────
SCREEN_WIDTH  = 1280
SCREEN_HEIGHT = 720
FPS           = 60
TITLE         = "Pacman 4 Players"
VERSION       = "1.0"
VOLUMEN_EFECTOS = 0.55    # 0.0 (silencio) a 1.0 (máximo)
# Daño y usar bayas del inventario: 65 % con la barra de efectos en su valor normal
# (si se mueve la barra, suben o bajan en la misma proporción que el resto)
VOLUMEN_DANO_Y_BAYAS = 0.65 / VOLUMEN_EFECTOS
VOLUMEN_ESTRELLA = 0.9    # la estrella del gigante suena por encima de todo
# Mientras suena la estrella, la música y los demás efectos bajan a esta fracción
ATENUAR_CON_ESTRELLA = 0.35
VOLUMEN_MUSICA  = 0.45    # la música viene grabada más fuerte que los efectos

# Música del multijugador (archivos en assets/musica/)
MUSICA_PARTE_1    = "Musica_parte_1.ogg"   # desde el inicio de la partida
MUSICA_PARTE_2    = "Musica_parte_2.ogg"   # después del cambio (no se repite)
MUSICA_MENU       = "Musica_menu.ogg"      # menú, configuración, pantalla de IP y sala (en bucle)
VOLUMEN_MUSICA_FIN_PARTIDA = 0.4           # al terminar la partida la música sigue, a esta fracción
MUSICA_CAMBIO_EN  = 3 * 60 + 30            # cuando el reloj marca 3:30 se desvanece la parte 1
MUSICA_FADEOUT_MS = 3000                   # duración del desvanecimiento
CORTAR_SONIDO_COMER = True  # corta el "waka" al entrar en una casilla sin bolita
VOLUMEN_SIRENA      = 0.6   # sirena de los fantasmas, relativo a VOLUMEN_EFECTOS (1.0 = igual)
VOLUMEN_OJOS        = 1.0   # ojos del fantasma comido volviendo a casa (vienen grabados bajitos)
SIRENA_DURANTE_ESTRELLA = False  # False: la sirena se calla mientras suena la estrella del gigante
GIGANTE_FADEOUT_MS  = 800  # ms en que la estrella se apaga suave al acabar la baya gigante (0 = corte en seco)

# ── Tiles ─────────────────────────────────────────────────────────────────────
TILE_SIZE = 32          # píxeles por celda del mapa

# ── Colores (placeholder, sin sprites) ───────────────────────────────────────
BLACK       = (0,   0,   0)
WHITE       = (255, 255, 255)
YELLOW      = (255, 220,   0)
BLUE        = (0,  100, 255)
RED         = (220,  30,  30)
ORANGE      = (255, 140,   0)
PINK        = (255, 100, 180)
CYAN        = (0,  220, 220)
GREEN       = (0,  200,  80)
DARK_BLUE   = (10,  10,  40)
GRAY        = (120, 120, 120)
LIGHT_GRAY  = (200, 200, 200)
PURPLE      = (140,  0, 220)
ICE_BLUE    = (160, 220, 255)
GOLD        = (255, 200,   0)
CELESTE     = (90, 230, 255)    # textos de congelar: más vivo que el azul de las paredes

# Borde negro de los textos que aparecen encima del mapa (multijugador), en píxeles
BORDE_TEXTO       = 3          # avisos grandes del centro
BORDE_TEXTO_CHICO = 2          # textos pequeños (ej. "Baya gigante: ...")

WALL_COLOR   = (33, 33, 255)     # azul de las paredes del Pac-Man arcade
WALL_INSET   = 0.25              # distancia del contorno al pasillo (fracción de casilla)
WALL_GAP     = 0.2               # separación de la línea doble del borde (INSET + GAP < 0.5)
FLOOR_COLOR  = DARK_BLUE
DOT_COLOR    = (255, 183, 174)   # color salmón de las bolitas del arcade
HUD_BG       = BLACK

# Colores de los 4 jugadores
# Mismos colores que los marcadores 1P (rojo), 2P (azul), P3 (amarillo), P4 (verde)
PLAYER_COLORS = [(224, 48, 40), (48, 120, 240), (240, 216, 16), (56, 196, 48)]

# ── Tiempos de partida ────────────────────────────────────────────────────────
MATCH_DURATION      = 5 * 60        # segundos totales
HALF_TIME           = MATCH_DURATION // 2   # 150 s → empiezan a reaparecer las bolitas
DOTS_RESPAWN_PER_SEC = 2                    # bolitas que reaparecen por segundo

# Multijugador: jugadores y fantasmas aceleran poco a poco durante la partida.
# Ritmo: +30 % cada 90 s, continuo (no de golpe), hasta que el reloj marca 1:00 (+80 %).
# Para quitarla: AUMENTO_VELOCIDAD = False
AUMENTO_VELOCIDAD        = True
AUMENTO_VEL_POR_TRAMO    = 0.30      # +30 %…
AUMENTO_VEL_TRAMO_SEG    = 90        # …cada 90 segundos
AUMENTO_VEL_HASTA_RELOJ  = 60        # deja de subir cuando el reloj marca 1:00

# Muerte súbita: si se acaba el tiempo sin ganador, ya no hay bolitas y gana el último vivo
MUERTE_SUBITA_FANTASMAS   = 1.10     # fantasmas = 110 % de la velocidad de los jugadores
MUERTE_SUBITA_AVISO_SEG   = 3.0      # segundos que dura el letrero grande
MUSICA_MUERTE_SUBITA_VEL  = 1.25     # la parte 2 suena así de rápida (y en bucle)

# ── Bolitas de XP ─────────────────────────────────────────────────────────────
DOT_XP        = 10
# Meta de XP en multijugador = XP total del mapa × fracción según cuántos juegan.
# Elegidas simulando partidas: un jugador muy bueno llega hacia los 3:15–3:20 de juego
# (pasada la mitad), porque necesita también bolitas de las que reaparecen desde las 2:30.
# Metas resultantes: 2 jugadores 2420 XP, 3 jugadores 2320 XP, 4 jugadores 2440 XP.
WIN_XP_FRACCION = {2: 0.75, 3: 0.60, 4: 0.53}

# ── Escudos y daño ────────────────────────────────────────────────────────────
MAX_SHIELDS         = 3
INVINCIBILITY_TIME  = 2.5          # segundos tras recibir daño

# Animación de muerte de Pac-Man (11 cuadros de la hoja del arcade)
PAC_DEATH_FRAMES     = 11
PAC_DEATH_FRAME_TIME = 0.11
# Pausa antes de mostrar al ganador, para que se vea morir al último eliminado
LAST_DEATH_DELAY     = PAC_DEATH_FRAMES * PAC_DEATH_FRAME_TIME + 0.1

# Pausa al comerse un fantasma (como el arcade). 0 = sin pausa
# Durante la pausa todo se detiene, incluidos los cronómetros: nadie gana ni pierde tiempo
PAUSA_COMER_FANTASMA_SOLO  = 0.6   # segundos, modo solitario
PAUSA_COMER_FANTASMA_MULTI = 0.35  # segundos, multijugador (más corta: interrumpe a todos)

# "READY… GO!" al empezar la partida (ambos modos), con el sonido ready_go.wav.
# El audio dura 3.65 s pero desde los 2.5 s es silencio: se arranca al terminar la voz.
READY_GO_DURACION = 2.5     # segundos con todo quieto (jugadores, fantasmas y reloj)
READY_GO_GO_EN    = 1.4     # en qué segundo del audio dice "GO" (cambia el texto)

# Avisos de bayas en pantalla (semitransparentes)
SOFT_NOTIFY_TIME    = 2.5          # segundos que dura el aviso
SOFT_NOTIFY_FADE    = 0.5          # últimos segundos en que se desvanece
SOFT_NOTIFY_ALPHA   = 230          # opacidad máxima (0 = invisible, 255 = sólido)

# ── Baya gigante ──────────────────────────────────────────────────────────────
GIANT_DURATION      = 10           # segundos activa en jugador
GIANT_RESPAWN       = 30           # segundos para reaparecer en mapa

# ── Bayas de inventario ───────────────────────────────────────────────────────
MAX_INVENTORY       = 3
ITEM_RESPAWN        = 15           # segundos para reaparecer en caja
ITEM_COOLDOWN       = 2            # segundos de enfriamiento al usar

BAYA_ICE_DURATION       = 5        # congela todos
FREEZE_BLINK_TIME       = 1.5      # últimos segundos en que los congelados parpadean
GIANT_BLINK_TIME        = 2.0      # últimos segundos de la baya gigante en que el jugador parpadea
GIANT_DRAW_SCALE        = 1.4      # tamaño del Pac-Man gigante respecto al normal
SPARKLE_EVERY           = 0.05     # segundos entre estrellas del gigante (menos = más estrellas)
GOD_BLINK_TIME          = 1.0      # últimos segundos de la baya god (dura 3 s) en que parpadea
BAYA_INVISIBLE_DURATION = 7        # invisibilidad
BAYA_GOD_DURATION       = 3        # inmortalidad

# Tipos de baya de inventario
BAYA_ICE        = "ice"
BAYA_INVISIBLE  = "invisible"
BAYA_GOD        = "god"

BAYA_COLORS = {
    BAYA_ICE:       ICE_BLUE,
    BAYA_INVISIBLE: PURPLE,
    BAYA_GOD:       GOLD,
}

BAYA_NAMES = {
    BAYA_ICE:       "Baya de Hielo",
    BAYA_INVISIBLE: "Baya Invisible",
    BAYA_GOD:       "Baya God",
}

# ── Fantasmas ─────────────────────────────────────────────────────────────────
GHOST_COLORS    = [RED, PINK, CYAN, ORANGE]
GHOST_SPEED     = 2.0              # tiles/segundo
GHOST_FRIGHT_SPEED_FACTOR = 0.6    # asustados van más lentos (arcade: ~50-60 %)
# Segundos que espera cada fantasma en la casa antes de salir (Blinky, Pinky, Inky, Clyde)
GHOST_RELEASE_DELAYS = (0.0, 1.5, 4.0, 7.0)
PLAYER_SPEED    = 3.5              # tiles/segundo

# ── Modos de juego ────────────────────────────────────────────────────────────
MODE_SOLO        = "solo"
MODE_MULTIPLAYER = "multiplayer"

# ── Red LAN ───────────────────────────────────────────────────────────────────
DEFAULT_PORT    = 5555
MIN_PLAYERS     = 2                # jugadores necesarios para iniciar una partida
BUFFER_SIZE     = 4096
TICK_RATE       = 20               # actualizaciones de red por segundo
# Multijugador: la baya gigante aparece por primera vez a los X segundos de partida
# (después del READY… GO!), para evitar muertes rápidas al inicio. Sus reapariciones
# siguientes usan el tiempo normal (GIANT_RESPAWN). 0 = aparece desde el inicio.
GIANT_PRIMERA_APARICION = 15
BAYA_AVISO_SEG    = 3.0                # cuánto dura "¡VE POR LA BAYA GIGANTE!" en pantalla
BAYA_AVISO_COLOR  = (255, 120, 255)    # fucsia, como la baya
# Cuadros del HUD de abajo (escudos, inventario, puntuación): cuando tu Pac-Man pasa
# por detrás se vuelven transparentes para no taparlo
HUD_ALFA_DEBAJO   = 70             # 0 = invisible, 255 = normal
HUD_FUNDIDO_SEG   = 0.15           # cuánto tarda en aclararse / volver
# Movimiento suave en multijugador: el cliente muestra todo este tiempo "atrasado" y
# desliza a jugadores y fantasmas entre dos estados del servidor (que llegan cada 50 ms).
# Más alto = más suave aunque la red tenga tirones, pero las teclas se sienten más tarde.
INTERPOLACION_RETRASO = 0.08       # segundos
INPUT_REENVIO   = 0.1              # se reenvían las teclas cada tanto aunque no cambien

# ── Mapa ──────────────────────────────────────────────────────────────────────
# Tamaño en tiles según número de jugadores
MAP_SIZE = {
    1: (21, 21),    # solo
    2: (25, 25),
    3: (29, 29),
    4: (33, 33),
}

# Tipos de tile
TILE_WALL       = 0
TILE_FLOOR      = 1
TILE_DOT        = 2
TILE_ITEM_BOX   = 3
TILE_GHOST_SPAWN = 4
TILE_PLAYER_SPAWN = 5
TILE_GHOST_DOOR = 6      # puerta de la casa: la cruzan los fantasmas, no los jugadores
GHOST_DOOR_COLOR = (255, 183, 255)   # rosa de la puerta del arcade

# Número de cajas de items por mapa
ITEM_BOXES_BY_PLAYERS = {2: 4, 3: 6, 4: 8}   # bayas en el mapa según jugadores

# ── Teclas de acción ──────────────────────────────────────────────────────────
# Cada jugador usa WASD + teclas 1/2/3 para usar bayas del inventario
# (en LAN, cada jugador usa su propio teclado)
import pygame

CONTROLS = {
    "up":    pygame.K_w,
    "down":  pygame.K_s,
    "left":  pygame.K_a,
    "right": pygame.K_d,
    "use_1": pygame.K_1,
    "use_2": pygame.K_2,
    "use_3": pygame.K_3,
}
