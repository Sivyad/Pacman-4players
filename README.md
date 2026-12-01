# Pac-Man 4 Players

El clásico Pac-Man, pero **para jugar de 2 a 4 amigos en red local (LAN)**, más un modo solitario clásico. Hecho en **Python** con **pygame-ce**.

## Modos de juego

### Modo solitario
Pac-Man clásico: come todas las bolitas, esquiva a los 4 fantasmas y usa las bolitas grandes para comértelos. Tienes 3 vidas.

### Multijugador LAN (2 a 4 jugadores)
Cada jugador controla su propio Pac-Man en el mismo laberinto, desde su PC:
- Las **bolitas** dan experiencia (XP). Gana quien llegue primero a la meta de XP o el último que quede vivo.
- Cada jugador tiene **3 escudos**: si un fantasma lo atrapa pierde uno, y sin escudos queda eliminado.
- **Bayas de inventario** (hasta 3, se usan con las teclas 1, 2 y 3):
  - **Hielo:** congela a los fantasmas y a los demás jugadores.
  - **Invisible:** los demás no te ven.
  - **God:** eres inmortal por un rato.
- **Baya gigante:** aparece a los 15 s de partida. Quien la come se vuelve gigante, es inmune a los fantasmas y puede comérselos (y a los demás jugadores).
- La partida dura **5 minutos**, y la velocidad va aumentando. Si se acaba el tiempo, empieza la **muerte súbita**: no hay más bolitas, los fantasmas son más rápidos y gana el último que sobreviva.

## Requisitos
- Python 3.10 o superior
- pygame-ce

```
pip install pygame-ce
```

## Cómo jugar
```
python main.py
```

### Controles

| Tecla | Acción |
|---|---|
| W A S D (o flechas en solitario) | Mover |
| 1, 2, 3 | Usar la baya de ese espacio del inventario |
| Enter | Iniciar la partida (el creador de la sala) |
| ESC | Menú de salida / volver |

### Partida en red
1. Todos deben estar conectados a la **misma red** (WiFi o cable).
2. Un jugador elige **Multijugador LAN → Crear sala**. En pantalla aparece su IP local (por ejemplo `192.168.1.5`).
3. Los demás escriben esa IP y presionan **Unirse**.
4. El creador presiona **Iniciar partida**.

Si Windows muestra una ventana del Firewall al crear la sala, hay que presionar **Permitir acceso**. El juego usa el puerto **5555**.

## Estructura del proyecto

| Archivo | Qué hace |
|---|---|
| `main.py` | Ventana, menús y cambio entre pantallas |
| `game.py` | Modo solitario |
| `server.py` | Servidor de la partida en red (manda en las reglas del juego) |
| `client.py` | Cliente: envía las teclas y dibuja lo que manda el servidor |
| `network.py` | Mensajes por red (JSON sobre TCP) |
| `player.py` | Pac-Man de cada jugador: movimiento, escudos, inventario |
| `ghost.py` | Fantasmas con IA estilo arcade |
| `items.py` | Bayas y baya gigante |
| `maze.py` | Laberintos |
| `hud.py` | Información en pantalla (tiempo, escudos, puntajes) |
| `audio.py` | Música y efectos de sonido |
| `sprites.py` | Carga y dibujo de imágenes |
| `menu_fondo.py` | Animación de fondo del menú principal |
| `config.py` | Opciones guardadas del jugador (volumen, pantalla completa, nombre) |
| `settings.py` | Todos los valores ajustables del juego |
| `tools/` | Scripts que prepararon los sprites y la fuente |
