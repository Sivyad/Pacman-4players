"""Efectos de sonido. Si la PC no tiene audio, todo queda en silencio sin romper el juego."""

import array
import os
import threading
import wave
from fractions import Fraction
import pygame
from settings import (VOLUMEN_EFECTOS, CORTAR_SONIDO_COMER, GIGANTE_FADEOUT_MS,
                      VOLUMEN_SIRENA, VOLUMEN_OJOS, SIRENA_DURANTE_ESTRELLA,
                      VOLUMEN_MUSICA, MUSICA_PARTE_1, MUSICA_PARTE_2,
                      MUSICA_CAMBIO_EN, MUSICA_FADEOUT_MS,
                      VOLUMEN_ESTRELLA, ATENUAR_CON_ESTRELLA, VOLUMEN_MUSICA_FIN_PARTIDA,
                      MUSICA_MUERTE_SUBITA_VEL, MUSICA_MENU, VOLUMEN_DANO_Y_BAYAS)

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sonidos")

_sonidos = {}
_rel     = {}                # volumen relativo de cada sonido (sirena 0.6, ojos 1.0, etc.)
# Volúmenes actuales: empiezan con los de settings.py y se cambian desde Configuración
_vol_efectos = VOLUMEN_EFECTOS
_vol_musica  = VOLUMEN_MUSICA
_canal_comer = None
_canal_gigante = None
_canal_sirena = None
_gigante_antes = False       # si en el fotograma anterior había un gigante
_CANALES_RESERVADOS = 4      # 0: comer, 1: estrella del gigante, 2: sirena, 3: música muerte súbita
_CANAL_MUSICA_RAPIDA = 3


def _canal(n):
    pygame.mixer.set_reserved(_CANALES_RESERVADOS)   # otros sonidos no los ocupan
    return pygame.mixer.Channel(n)


def _mixer_listo():
    try:
        return pygame.mixer.get_init() is not None
    except pygame.error:
        return False


# Sonidos que suenan más fuerte que el resto de efectos (multiplicador del volumen de efectos)
_REFUERZO = {
    "sonido_daño.wav":      VOLUMEN_DANO_Y_BAYAS,
    "sonido_congelar.wav":  VOLUMEN_DANO_Y_BAYAS,
    "sonido_invisible.wav": VOLUMEN_DANO_Y_BAYAS,
    "sonido_inmortal.wav":  VOLUMEN_DANO_Y_BAYAS,
}


def _sonido(archivo):
    if archivo not in _sonidos:
        path = os.path.join(_DIR, archivo)
        snd = None
        if _mixer_listo() and os.path.exists(path):
            try:
                snd = pygame.mixer.Sound(path)
                _rel[archivo] = _REFUERZO.get(archivo, 1.0)
                snd.set_volume(min(1.0, _vol_efectos * _rel[archivo]))
            except pygame.error:
                snd = None
        _sonidos[archivo] = snd
    return _sonidos[archivo]


_waka_pendiente = False


def aplicar_volumenes(musica, efectos):
    """Cambia los volúmenes al instante (desde Configuración). 0.0 = silencio, 1.0 = máximo.
    Actualiza también los sonidos ya cargados y la música que esté sonando."""
    global _vol_musica, _vol_efectos
    _vol_musica  = max(0.0, min(1.0, musica))
    _vol_efectos = max(0.0, min(1.0, efectos))
    for clave, snd in _sonidos.items():
        if snd is not None:
            snd.set_volume(min(1.0, _vol_efectos * _rel.get(clave, 1.0)))
    if not _mixer_listo():
        return
    if _musica_rapida is not None:
        _musica_rapida.set_volume(_vol_musica)
    if not _desvaneciendo:
        pygame.mixer.music.set_volume(_vol_musica * _atenuacion)


def probar_efecto():
    """Sonido corto para escuchar el volumen de efectos al moverlo en Configuración."""
    snd = _sonido("pacman_comeindo_baya.wav")
    if snd is not None and _mixer_listo():
        pygame.mixer.Channel(0).play(snd)        # canal fijo: no se amontonan al arrastrar


def comer_bolita():
    """'Waka waka' de tu Pac-Man: si ya está sonando, queda uno pendiente que se toca
    al terminar (ver actualizar), para que suene continuo mientras come, sin encimarse.
    No se usa la cola de pygame porque al cortar el canal arranca lo que hay en cola."""
    global _canal_comer, _waka_pendiente
    snd = _sonido("pacman comiendo.wav")
    if snd is None:
        return
    if _canal_comer is None:
        _canal_comer = _canal(0)
    if not _canal_comer.get_busy():
        _canal_comer.play(snd)
    else:
        _waka_pendiente = True


def actualizar():
    """Llamar en cada fotograma: toca el 'waka' pendiente cuando el canal queda libre."""
    global _waka_pendiente
    if _waka_pendiente and _canal_comer is not None and not _canal_comer.get_busy():
        _waka_pendiente = False
        _canal_comer.play(_sonido("pacman comiendo.wav"))


def dejar_de_comer():
    """Corta el 'waka' en seco (y el pendiente) al pasar por una casilla sin bolita."""
    global _waka_pendiente
    if CORTAR_SONIDO_COMER and _canal_comer is not None:
        _waka_pendiente = False
        _canal_comer.stop()


def musica_gigante(activa):
    """Llamar en cada fotograma con True mientras haya algún Pac-Man gigante en la partida.
    Toca la estrella UNA vez al agarrar la baya (sin repetir) y la corta al acabar el efecto."""
    global _canal_gigante, _gigante_antes
    if activa and not _gigante_antes:                # recién se agarró la baya
        snd = _sonido("estrella-mario-bross.wav")
        if snd is not None:
            # Más fuerte que los demás efectos (y sigue la barra de volumen de efectos)
            snd.set_volume(min(1.0, VOLUMEN_ESTRELLA * _vol_efectos / VOLUMEN_EFECTOS))
            if _canal_gigante is None:
                _canal_gigante = _canal(1)
            _canal_gigante.play(snd)                 # una sola vez
    elif not activa and _gigante_antes:              # se acabó el gigante
        if _canal_gigante is not None:
            if GIGANTE_FADEOUT_MS > 0:
                _canal_gigante.fadeout(GIGANTE_FADEOUT_MS)
            else:
                _canal_gigante.stop()                # corte en seco
    _gigante_antes = activa
    _aplicar_atenuacion(activa)


_atenuacion = 1.0            # 1.0 = volumen normal; baja mientras suena la estrella
_PASO_ATENUACION = 0.04      # cuánto cambia por fotograma (~0.4 s de bajada/subida)


def _aplicar_atenuacion(estrella_sonando):
    """Mientras suena la estrella, la música y todos los demás canales bajan a
    ATENUAR_CON_ESTRELLA; al terminar vuelven poco a poco al volumen normal.
    Se aplica en cada fotograma porque al tocar un sonido nuevo pygame reinicia
    el volumen de su canal."""
    global _atenuacion
    objetivo = ATENUAR_CON_ESTRELLA if estrella_sonando else 1.0
    if _atenuacion < objetivo:
        _atenuacion = min(objetivo, _atenuacion + _PASO_ATENUACION)
    elif _atenuacion > objetivo:
        _atenuacion = max(objetivo, _atenuacion - _PASO_ATENUACION)
    if not _mixer_listo():
        return
    for i in range(pygame.mixer.get_num_channels()):
        if i != 1:                                   # el canal 1 es la estrella
            pygame.mixer.Channel(i).set_volume(_atenuacion)
    if not _desvaneciendo:                           # no pisar el desvanecimiento de la música
        pygame.mixer.music.set_volume(_vol_musica * _atenuacion)


def comer_fantasma():
    """Efecto corto al comerse un fantasma. Usa cualquier canal libre (no reservado),
    así no corta las sirenas, la estrella ni el 'waka', y si se comen dos a la vez
    suenan los dos."""
    snd = _sonido("comer_fantasma.wav")
    if snd is not None:
        snd.play()


def ready_go():
    """Voz del inicio de partida ("READY… GO!"). Canal libre."""
    snd = _sonido("ready_go.wav")
    if snd is not None:
        snd.play()


def boton():
    """Se machucó un botón. Canal libre: si se hace clic rápido, no se cortan entre sí."""
    snd = _sonido("machucar_boton.wav")
    if snd is not None:
        snd.play()


def comer_baya():
    """Tu Pac-Man comió una baya (de inventario o la gigante). Canal libre: no corta
    el 'waka', las sirenas ni la estrella."""
    snd = _sonido("pacman_comeindo_baya.wav")
    if snd is not None:
        snd.play()


def congelar():
    """Alguien usó la baya de hielo. Canal libre: no corta música, sirenas ni la estrella."""
    snd = _sonido("sonido_congelar.wav")
    if snd is not None:
        snd.play()


def invisible():
    """Tu Pac-Man usó la baya invisible. Canal libre: no corta música ni otros sonidos."""
    snd = _sonido("sonido_invisible.wav")
    if snd is not None:
        snd.play()


def inmortal():
    """Tu Pac-Man usó la baya god. Canal libre: no corta música ni otros sonidos."""
    snd = _sonido("sonido_inmortal.wav")
    if snd is not None:
        snd.play()


def dano():
    """Tu Pac-Man perdió un escudo (sin morir). Canal libre: no corta otros sonidos."""
    snd = _sonido("sonido_daño.wav")
    if snd is not None:
        snd.play()


def muerte_pacman():
    """Sonido de muerte de Pac-Man. Va en un canal libre (no reservado): detener_todo()
    no lo corta, así se escucha completo aunque la partida termine con esa muerte."""
    snd = _sonido("muerte pacman.wav")
    if snd is not None:
        snd.play()


def _sonido_en_bucle(archivo, umbral=300):
    """Carga un sonido quitándole el silencio del inicio y del final, para que al
    repetirse en bucle no quede un hueco. El archivo original no se modifica.
    Si el formato no coincide con el del mezclador, se carga tal cual."""
    clave = ("bucle", archivo)
    if clave in _sonidos:
        return _sonidos[clave]
    snd = None
    path = os.path.join(_DIR, archivo)
    if _mixer_listo() and os.path.exists(path):
        try:
            freq, size, canales = pygame.mixer.get_init()
            with wave.open(path) as w:
                formato_ok = (w.getframerate() == freq and w.getsampwidth() == 2
                              and abs(size) == 16 and w.getnchannels() == canales)
                datos = w.readframes(w.getnframes())
            if formato_ok:
                muestras = array.array("h", datos)
                paso = canales                       # una muestra por canal en cada cuadro
                fuertes = [i for i in range(0, len(muestras), paso)
                           if abs(muestras[i]) > umbral]
                if fuertes:
                    muestras = muestras[fuertes[0]:fuertes[-1] + paso]
                snd = pygame.mixer.Sound(buffer=muestras.tobytes())
            else:
                snd = pygame.mixer.Sound(path)
        except (pygame.error, wave.Error, OSError):
            snd = None
    if snd is not None:
        # Los ojos vienen grabados muy bajitos: suenan al volumen completo de efectos
        rel = VOLUMEN_OJOS if archivo == SIRENA_OJOS else VOLUMEN_SIRENA
        snd.set_volume(_vol_efectos * rel)
        _rel[clave] = rel
    _sonidos[clave] = snd
    return snd


SIRENA_NORMAL  = "sirena_fantasma.wav"             # fantasmas caminando
SIRENA_SUSTO   = "Pac-Man Power Pellet Siren.wav"  # fantasmas asustados
SIRENA_OJOS    = "Ojos flotantes fantasma.wav"     # fantasma comido volviendo a su casa


def sirena(caminando, asustados=False, ojos=False):
    """Llamar en cada fotograma.
    - ojos: algún fantasma comido vuelve a su casa → sonido de ojos (máxima prioridad).
    - asustados: algún fantasma huye (baya gigante / pastilla) → sirena de susto.
    - caminando: algún fantasma se mueve (no congelado) → sirena normal.
    Las tres comparten canal: al cambiar de estado se reemplaza una por la otra.
    Con SIRENA_DURANTE_ESTRELLA = False la sirena normal se calla durante la estrella
    del gigante (la de susto y la de ojos sí suenan, porque son parte del gigante)."""
    global _canal_sirena
    if ojos:
        archivo = SIRENA_OJOS
    elif asustados and caminando:
        archivo = SIRENA_SUSTO
    elif caminando and (SIRENA_DURANTE_ESTRELLA or not _gigante_antes):
        archivo = SIRENA_NORMAL
    else:
        archivo = None

    if archivo is None:
        if _canal_sirena is not None and _canal_sirena.get_busy():
            _canal_sirena.fadeout(150)
        return
    snd = _sonido_en_bucle(archivo)
    if snd is None:
        return
    if _canal_sirena is None:
        _canal_sirena = _canal(2)
    if not _canal_sirena.get_busy() or _canal_sirena.get_sound() is not snd:
        _canal_sirena.play(snd, loops=-1)            # -1 = en bucle


_MUSICA_DIR      = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "musica")
_musica_actual   = None     # archivo que está sonando (o desvaneciéndose)
_musica_siguiente = None    # archivo que arranca cuando termine el desvanecimiento
_desvaneciendo   = False


def _tocar_musica(archivo, bucle=False):
    global _musica_actual
    _musica_actual = archivo
    if not archivo or not _mixer_listo():
        return
    path = os.path.join(_MUSICA_DIR, archivo)
    if not os.path.exists(path):
        return
    try:
        # pygame.mixer.music lee el archivo de a poco (no lo carga entero en memoria)
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(_vol_musica * _atenuacion)
        pygame.mixer.music.play(-1 if bucle else 0)   # -1 = en bucle; 0 = una sola vez
    except pygame.error:
        pass


def musica_menu():
    """Llamar en cada fotograma del menú, Configuración, pantalla de IP y sala de espera.
    Si ya está sonando no hace nada, así al pasar de una pantalla a otra sigue sin cortarse."""
    if not _mixer_listo():
        return
    if _musica_actual == MUSICA_MENU and pygame.mixer.music.get_busy():
        return
    detener_todo()                 # por si quedó algo de la partida
    _tocar_musica(MUSICA_MENU, bucle=True)


def parar_musica_menu():
    """Al entrar a una partida (solitario o multijugador): se apaga la música del menú."""
    if _musica_actual == MUSICA_MENU:
        detener_musica()


_musica_rapida   = None     # parte 2 acelerada (Sound), preparada en segundo plano
_precargando     = False
_en_muerte_subita = False


def precargar_muerte_subita(en_hilo=True):
    """Prepara la parte 2 acelerada (MUSICA_MUERTE_SUBITA_VEL), para que al empezar la
    muerte súbita el juego no se trabe. pygame no puede acelerar la música mientras
    suena: se decodifica el archivo y se le quita 1 de cada N cuadros de audio (como en
    los arcades, al ir más rápido también suena más agudo).
    Ojo: aunque sea en un hilo aparte, decodificar el archivo frena a todo el programa
    ~1 s (en la PC del host, también al servidor). Por eso se llama al abrir el juego
    (precargar_todo) y queda guardada para todas las partidas."""
    global _precargando
    if _musica_rapida is not None or _precargando or not MUSICA_PARTE_2 or not _mixer_listo():
        return
    _precargando = True

    def trabajo():
        global _musica_rapida, _precargando
        try:
            path = os.path.join(_MUSICA_DIR, MUSICA_PARTE_2)
            if not os.path.exists(path):
                return
            raw = pygame.mixer.Sound(path).get_raw()
            freq, size, canales = pygame.mixer.get_init()
            bytes_cuadro = abs(size) // 8 * canales
            vel = Fraction(MUSICA_MUERTE_SUBITA_VEL).limit_denominator(8)
            n, k = vel.numerator, vel.denominator         # de cada n cuadros quedan k
            bloque_in, bloque_out = n * bytes_cuadro, k * bytes_cuadro
            bloques = len(raw) // bloque_in
            out = bytearray(bloques * bloque_out)
            for b in range(bloque_out):                   # copia byte a byte en C (rápido)
                out[b::bloque_out] = raw[b:bloques * bloque_in:bloque_in]
            snd = pygame.mixer.Sound(buffer=bytes(out))
            snd.set_volume(_vol_musica)
            _musica_rapida = snd
        except (pygame.error, OSError, ValueError):
            pass
        finally:
            _precargando = False

    if en_hilo:
        threading.Thread(target=trabajo, daemon=True).start()
    else:
        trabajo()


def precargar_todo():
    """Al abrir el juego: carga todos los efectos, las sirenas (recortadas) y la música
    acelerada. Si se cargaran recién al usarse, el primer susto, la primera estrella,
    etc. trabarían el juego un instante (y en el host, a la partida de todos)."""
    if not _mixer_listo():
        return
    for archivo in ("pacman comiendo.wav", "pacman_comeindo_baya.wav", "estrella-mario-bross.wav",
                    "comer_fantasma.wav", "ready_go.wav", "machucar_boton.wav",
                    "sonido_congelar.wav", "sonido_invisible.wav", "sonido_inmortal.wav",
                    "sonido_daño.wav", "muerte pacman.wav"):
        _sonido(archivo)
    for archivo in (SIRENA_NORMAL, SIRENA_SUSTO, SIRENA_OJOS):
        _sonido_en_bucle(archivo)
    precargar_muerte_subita(en_hilo=False)


def musica_partida(match_timer, muerte_subita=False):
    """Llamar en cada fotograma de la partida multijugador con el reloj (segundos que
    quedan). Todas las PCs usan el reloj del servidor, así que cambian a la vez:
    - reloj > 3:30 → parte 1
    - reloj ≤ 3:30 → la parte 1 se desvanece y luego arranca la parte 2 (si ya existe).
    - muerte súbita → la parte 2 acelerada, en bucle."""
    global _musica_siguiente, _desvaneciendo, _en_muerte_subita
    if not _mixer_listo():
        return
    if muerte_subita:
        if not _en_muerte_subita:
            _en_muerte_subita = True
            _desvaneciendo = False
            pygame.mixer.music.fadeout(600)         # se va la parte 2 normal…
        canal = pygame.mixer.Channel(_CANAL_MUSICA_RAPIDA)
        if _musica_rapida is not None and not canal.get_busy():
            canal.play(_musica_rapida, loops=-1)    # …y entra la acelerada, en bucle
        elif _musica_rapida is None:
            precargar_muerte_subita()               # por si no se preparó antes
        return
    deseada = MUSICA_PARTE_1 if match_timer > MUSICA_CAMBIO_EN else MUSICA_PARTE_2
    if _desvaneciendo:
        # Esperar a que termine el desvanecimiento y arrancar la siguiente (si hay)
        if not pygame.mixer.music.get_busy():
            _desvaneciendo = False
            _tocar_musica(_musica_siguiente)
        return
    if deseada != _musica_actual:
        if _musica_actual and pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(MUSICA_FADEOUT_MS)   # se desvanece…
            _musica_siguiente = deseada                     # …y después arranca la otra
            _desvaneciendo = True
        else:
            _tocar_musica(deseada)


def detener_musica():
    global _musica_actual, _musica_siguiente, _desvaneciendo, _en_muerte_subita
    _musica_actual = _musica_siguiente = None
    _desvaneciendo = False
    _en_muerte_subita = False
    if _mixer_listo():
        pygame.mixer.music.stop()
        pygame.mixer.Channel(_CANAL_MUSICA_RAPIDA).stop()


def fin_de_partida():
    """Llamar en cada fotograma de la pantalla final (y mientras siguen en la sala).
    Calla los efectos de la partida (waka, estrella, sirenas) y deja la música sonando
    hasta que termine sola, bajando poco a poco a VOLUMEN_MUSICA_FIN_PARTIDA.
    No toca los canales libres: el sonido de muerte del último eliminado se oye completo."""
    global _waka_pendiente, _gigante_antes, _atenuacion
    _waka_pendiente = False
    _gigante_antes = False
    _atenuacion = 1.0
    for canal in (_canal_comer, _canal_gigante, _canal_sirena):
        if canal is not None and canal.get_busy():
            canal.stop()
    if not _mixer_listo():
        return

    def acercar(actual, objetivo, paso):
        return max(objetivo, actual - paso) if actual > objetivo else min(objetivo, actual + paso)

    for i in range(pygame.mixer.get_num_channels()):
        if i != _CANAL_MUSICA_RAPIDA:
            pygame.mixer.Channel(i).set_volume(1.0)
    # Música de la muerte súbita (canal propio): baja igual que la otra (~1.5 s)
    canal = pygame.mixer.Channel(_CANAL_MUSICA_RAPIDA)
    canal.set_volume(acercar(canal.get_volume(), VOLUMEN_MUSICA_FIN_PARTIDA, 0.011))
    if _desvaneciendo:
        return                     # terminó justo en el cambio de música: que se apague
    objetivo = _vol_musica * VOLUMEN_MUSICA_FIN_PARTIDA
    actual   = pygame.mixer.music.get_volume()
    if abs(actual - objetivo) > 0.005:
        pygame.mixer.music.set_volume(acercar(actual, objetivo, 0.005))


def detener_todo():
    """Al salir de la partida (fin, desconexión): que no quede nada sonando."""
    global _waka_pendiente, _gigante_antes, _atenuacion
    _waka_pendiente = False
    _gigante_antes = False
    _atenuacion = 1.0
    detener_musica()
    if _mixer_listo():
        for i in range(pygame.mixer.get_num_channels()):
            pygame.mixer.Channel(i).set_volume(1.0)
    for canal in (_canal_comer, _canal_gigante, _canal_sirena):
        if canal is not None:
            canal.stop()
