import math
import random
import pygame
from settings import *

# ── Templates de mapas clásicos estilo Pacman ─────────────────────────────────
# '#' = pared   '.' = suelo
# Cada template es simétrico izquierda-derecha.
# La zona central es limpiada en _place_spawns para el cuadro de fantasmas.

_MAP_21 = [
    "#####################",
    "#.........#.........#",
    "#.##.####.#.####.##.#",
    "#.##.####.#.####.##.#",
    "#...................#",
    "#.##.#.#######.#.##.#",
    "#....#.........#....#",
    "#.##.##.#####.##.##.#",
    "#.##.............##.#",
    "#....##.#####.##....#",
    "#.##.##.#####.##.##.#",
    "#.......#####.......#",
    "#.##.##.#####.##.##.#",
    "#....##.......##....#",
    "#.##.##.#####.##.##.#",
    "#...................#",
    "#.##.#.#######.#.##.#",
    "#....#.........#....#",
    "#.######.###.######.#",
    "#...................#",
    "#####################",
]

_MAP_25 = [
    "#########################",
    "#...........#...........#",
    "#.##.#.####.#.####.#.##.#",
    "#.##.#.####.#.####.#.##.#",
    "#.......................#",
    "#.##.#.####.#.####.#.##.#",
    "#.......................#",
    "#.##.#.#.#######.#.#.##.#",
    "#......#.........#......#",
    "#.##.#.##.#####.##.#.##.#",
    "#.##.#.............#.##.#",
    "#......##.#####.##......#",
    "#.##.#.##.#####.##.#.##.#",
    "#.........#####.........#",
    "#.##.#.##.#####.##.#.##.#",
    "#......##.......##......#",
    "#.##.#.##.#####.##.#.##.#",
    "#.......................#",
    "#.##.#.#.#######.#.#.##.#",
    "#.......................#",
    "#.##.#.#.#######.#.#.##.#",
    "#......#.........#......#",
    "#.########.###.########.#",
    "#.......................#",
    "#########################",
]

_MAP_29 = [
    "#############################",
    "#.............#.............#",
    "#.###.#.#####.#.#####.#.###.#",
    "#.###.#.#####.#.#####.#.###.#",
    "#.###.#.#####.#.#####.#.###.#",
    "#...........................#",
    "#.###.#.#####.#.#####.#.###.#",
    "#...........................#",
    "#.###.#.##.#######.##.#.###.#",
    "#.......##.........##.......#",
    "#.###.#.###.#####.###.#.###.#",
    "#.###.#.###.#####.###.#.###.#",
    "#.###.#...............#.###.#",
    "#.......###.#####.###.......#",
    "#.###.#.###.#####.###.#.###.#",
    "#...........#####...........#",
    "#.###.#.###.#####.###.#.###.#",
    "#.......###.......###.......#",
    "#.###.#.###.#####.###.#.###.#",
    "#.###.#.###.#####.###.#.###.#",
    "#...........................#",
    "#.###.#.##.#######.##.#.###.#",
    "#...........................#",
    "#.###.#.##.#######.##.#.###.#",
    "#.......##.........##.......#",
    "#.##########.###.##########.#",
    "#.##########.###.##########.#",
    "#...........................#",
    "#############################",
]

_MAP_33 = [
    "#################################",
    "#...............#...............#",
    "#.####.##.#####.#.#####.##.####.#",
    "#.####.##.#####.#.#####.##.####.#",
    "#.####.##.#####.#.#####.##.####.#",
    "#...............................#",
    "#.####.##.#####.#.#####.##.####.#",
    "#.####.##.#####.#.#####.##.####.#",
    "#...............................#",
    "#.####.##.##.#######.##.##.####.#",
    "#.####.##.##.#######.##.##.####.#",
    "#.........##.........##.........#",
    "#.####.##.###.#####.###.##.####.#",
    "#.####.##.###.#####.###.##.####.#",
    "#.####.##...............##.####.#",
    "#.........###.#####.###.........#",
    "#.####.##.###.#####.###.##.####.#",
    "#.............#####.............#",
    "#.####.##.###.#####.###.##.####.#",
    "#.........###.......###.........#",
    "#.####.##.###.#####.###.##.####.#",
    "#.####.##.###.#####.###.##.####.#",
    "#...............................#",
    "#.####.##.##.#######.##.##.####.#",
    "#.####.##.##.#######.##.##.####.#",
    "#...............................#",
    "#.####.##.##.#######.##.##.####.#",
    "#.####.##.##.#######.##.##.####.#",
    "#.........##.........##.........#",
    "#.############.###.############.#",
    "#.############.###.############.#",
    "#...............................#",
    "#################################",
]

_CLASSIC_TEMPLATES = {1: _MAP_21, 2: _MAP_25, 3: _MAP_29, 4: _MAP_33}


class Maze:
    """
    Genera y renderiza el mapa del juego.
    Mapas abiertos: habitaciones conectadas por corredores amplios.
    """

    def __init__(self, num_players=4, map_index=0):
        self.num_players     = num_players
        self.cols, self.rows = MAP_SIZE.get(num_players, (33, 33))
        self.map_index       = map_index
        self.grid = []          # grid[row][col] = tipo de tile
        self.dot_positions = [] # lista de (col, row) con bolitas
        self.item_boxes = []    # lista de (col, row) con cajas
        self.ghost_spawns = []  # lista de (col, row)
        self.ghost_door   = None  # (col, row) de la puerta de la casa de fantasmas
        self.player_spawns = [] # lista de (col, row) por jugador
        self.giant_berry_pos = None  # (col, row)
        self._wall_cache     = None  # paredes ya dibujadas (se genera al primer draw)
        self._fondo_cache    = None  # piso + puerta + paredes en una sola imagen

        # tile_px: tamaño de tile en píxeles para rendering (escala automática para que
        # el mapa completo quepa siempre en pantalla, dejando 36px para el HUD)
        hud_height = 36
        self.tile_px = min(SCREEN_WIDTH // self.cols,
                           (SCREEN_HEIGHT - hud_height) // self.rows)

        self._generate(map_index)
        self._remove_dead_ends()
        self._ensure_connectivity()
        self._place_elements()

    # ── Generación ────────────────────────────────────────────────────────────

    def _generate(self, index):
        """Elige el layout según el índice de mapa."""
        if index == 0:
            self._gen_classic()
        else:
            self._gen_procedural(variant=index - 1)

    def _empty_grid(self):
        self.grid = [[TILE_FLOOR] * self.cols for _ in range(self.rows)]

    def _all_walls(self):
        self.grid = [[TILE_WALL] * self.cols for _ in range(self.rows)]

    def _add_border(self):
        for r in range(self.rows):
            self.grid[r][0] = TILE_WALL
            self.grid[r][self.cols - 1] = TILE_WALL
        for c in range(self.cols):
            self.grid[0][c] = TILE_WALL
            self.grid[self.rows - 1][c] = TILE_WALL

    def _open_center(self):
        """Limpia una zona 6×7 en el centro: la casa de fantasmas (5×4) y un pasillo alrededor."""
        mid_r, mid_c = self.rows // 2, self.cols // 2
        for dr in range(-2, 4):
            for dc in range(-3, 4):
                rr, cc = mid_r + dr, mid_c + dc
                if 1 <= rr <= self.rows - 2 and 1 <= cc <= self.cols - 2:
                    self.grid[rr][cc] = TILE_FLOOR

    # ── Generador 1: template clásico estilo Pacman ──────────────────────────

    def _gen_classic(self):
        """
        Parsea el template prediseñado estilo Pacman para el tamaño actual.
        Cada tamaño de mapa tiene su propio template simétrico.
        """
        num_p    = next((k for k, v in MAP_SIZE.items()
                         if v == (self.cols, self.rows)), 1)
        template = _CLASSIC_TEMPLATES.get(num_p, _MAP_21)

        self.grid = []
        for row_str in template:
            row = [TILE_WALL if ch == '#' else TILE_FLOOR for ch in row_str]
            self.grid.append(row)

        # Ajuste de seguridad si las dimensiones no coinciden exactamente
        while len(self.grid) < self.rows:
            self.grid.append([TILE_WALL] * self.cols)
        self.grid = self.grid[:self.rows]
        for r in range(self.rows):
            while len(self.grid[r]) < self.cols:
                self.grid[r].append(TILE_WALL)
            self.grid[r] = self.grid[r][:self.cols]

        self._open_center()

    # ── Generador 2 y 3: laberinto simétrico procedural (DFS) ────────────────

    def _gen_procedural(self, variant=0):
        """
        Laberinto simétrico izquierda-derecha generado con DFS recursivo.
        variant=0: corridors más cerrados; variant=1: más abierto con loops extra.
        """
        rng = random.Random(variant * 9973 + self.rows * 31 + self.cols * 17)
        self._all_walls()

        # Número de "celdas" en la grilla del laberinto.
        # Cada celda ocupa 1 tile; la pared entre dos celdas es 1 tile.
        # Trabajamos la mitad izquierda y luego la reflejamos.
        n_rows = (self.rows - 1) // 2
        half_w = self.cols // 2             # ancho de la mitad izquierda
        n_cols = max(1, half_w // 2)        # celdas horizontales en la mitad izq

        visited = set()

        def tile_pos(cr, cc):
            return 1 + cr * 2, 1 + cc * 2

        def carve(cr, cc):
            visited.add((cr, cc))
            r, c = tile_pos(cr, cc)
            if 0 < r < self.rows - 1 and 0 < c < self.cols - 1:
                self.grid[r][c] = TILE_FLOOR
            dirs = [(0, 1), (1, 0), (0, -1), (-1, 0)]
            rng.shuffle(dirs)
            for dr, dc in dirs:
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < n_rows and 0 <= nc < n_cols and (nr, nc) not in visited:
                    # Abrir la pared entre la celda actual y la vecina
                    wr, wc = r + dr, c + dc
                    if 0 < wr < self.rows - 1 and 0 < wc < self.cols - 1:
                        self.grid[wr][wc] = TILE_FLOOR
                    carve(nr, nc)

        carve(0, 0)

        # Añadir loops para evitar callejones excesivos
        loop_chance = 0.35 + variant * 0.20
        for cr in range(n_rows):
            for cc in range(n_cols):
                r, c = tile_pos(cr, cc)
                # Pared derecha entre cc y cc+1
                if cc + 1 < n_cols and rng.random() < loop_chance:
                    if 0 < r < self.rows - 1 and 0 < c + 1 < self.cols - 1:
                        self.grid[r][c + 1] = TILE_FLOOR
                # Pared inferior entre cr y cr+1
                if cr + 1 < n_rows and rng.random() < loop_chance:
                    if 0 < r + 1 < self.rows - 1 and 0 < c < self.cols - 1:
                        self.grid[r + 1][c] = TILE_FLOOR

        # Reflejar mitad izquierda a la derecha
        for r in range(self.rows):
            for c in range(half_w):
                self.grid[r][self.cols - 1 - c] = self.grid[r][c]

        # Conectar ambas mitades a través de la columna central
        _, left_edge = tile_pos(0, n_cols - 1)
        right_edge = self.cols - 1 - left_edge
        for cr in range(n_rows):
            r, _ = tile_pos(cr, n_cols - 1)
            if self.grid[r][left_edge] == TILE_FLOOR:
                for c in range(left_edge + 1, right_edge):
                    self.grid[r][c] = TILE_FLOOR

        self._add_border()
        self._open_center()

    # ── Conectividad ──────────────────────────────────────────────────────────

    def _ensure_connectivity(self):
        """
        BFS desde el primer tile FLOOR interior accesible.
        Convierte en WALL todo tile FLOOR que no sea alcanzable desde ese punto,
        eliminando zonas aisladas donde el jugador no puede entrar ni recoger bolitas.
        """
        from collections import deque

        # Buscar primer tile FLOOR interior
        start = None
        for r in range(1, self.rows - 1):
            for c in range(1, self.cols - 1):
                if self.grid[r][c] == TILE_FLOOR:
                    start = (c, r)
                    break
            if start:
                break

        if not start:
            return

        # BFS para encontrar todos los tiles alcanzables
        reachable = set()
        queue     = deque([start])
        reachable.add(start)

        while queue:
            c, r = queue.popleft()
            for dc, dr in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                nc, nr = c + dc, r + dr
                if (nc, nr) not in reachable:
                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        if self.grid[nr][nc] == TILE_FLOOR:
                            reachable.add((nc, nr))
                            queue.append((nc, nr))

        # Convertir tiles FLOOR inalcanzables en WALL
        for r in range(self.rows):
            for c in range(self.cols):
                if self.grid[r][c] == TILE_FLOOR and (c, r) not in reachable:
                    self.grid[r][c] = TILE_WALL

    def _floor_neighbors(self, c, r):
        return sum(1 for dc, dr in ((0, 1), (0, -1), (1, 0), (-1, 0))
                   if self._is_floor(c + dc, r + dr))

    def _set_symmetric(self, c, r, tile):
        self.grid[r][c] = tile
        self.grid[r][self.cols - 1 - c] = tile

    def _remove_dead_ends(self):
        """
        Elimina todo callejón sin salida (tile FLOOR con ≤1 vecino FLOOR).
        Abre la pared vecina que lo une a otro pasillo; si ninguna sirve,
        rellena el callejón. Se aplica en espejo para conservar la simetría.
        """
        changed = True
        while changed:
            changed = False
            for r in range(1, self.rows - 1):
                for c in range(1, self.cols // 2 + 1):
                    if self.grid[r][c] != TILE_FLOOR:
                        continue
                    if self._floor_neighbors(c, r) > 1:
                        continue
                    best, best_score = None, 0
                    for dc, dr in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                        wc, wr = c + dc, r + dr
                        if not (1 <= wc <= self.cols - 2 and 1 <= wr <= self.rows - 2):
                            continue
                        if self.grid[wr][wc] != TILE_WALL:
                            continue
                        score = self._floor_neighbors(wc, wr) - 1
                        if score > best_score:
                            best, best_score = (wc, wr), score
                    if best:
                        self._set_symmetric(best[0], best[1], TILE_FLOOR)
                    else:
                        self._set_symmetric(c, r, TILE_WALL)
                    changed = True

    # ── Colocación de elementos ───────────────────────────────────────────────

    def _is_floor(self, c, r):
        return (0 <= r < self.rows and 0 <= c < self.cols
                and self.grid[r][c] == TILE_FLOOR)

    def _place_elements(self):
        """Coloca spawns, bolitas, cajas e items sobre el mapa generado."""
        self._place_spawns()
        if self.num_players > 1:
            self._place_item_boxes()
            self._place_giant_berry()
        self._place_dots()

    def _floor_cells(self, exclude=None):
        """Retorna todas las celdas FLOOR no excluidas."""
        exclude = set(exclude or [])
        return [(c, r) for r in range(self.rows)
                for c in range(self.cols)
                if self.grid[r][c] == TILE_FLOOR and (c, r) not in exclude]

    def _place_spawns(self):
        """Coloca spawns de jugadores en las 4 esquinas y fantasmas en el centro."""
        pad = 2
        floors = self._floor_cells()
        top    = min(floors, key=lambda p: (abs(p[0] - pad) + abs(p[1] - pad), p[1], p[0]))
        bottom = min(floors, key=lambda p: (abs(p[0] - pad) + abs(p[1] - (self.rows - 1 - pad)),
                                            -p[1], p[0]))
        corners = [
            top,
            (self.cols - 1 - top[0], top[1]),
            bottom,
            (self.cols - 1 - bottom[0], bottom[1]),
        ]
        for c, r in corners:
            self.grid[r][c] = TILE_PLAYER_SPAWN
        self.player_spawns = corners

        self._build_ghost_house()

    def _build_ghost_house(self):
        """
        Casa de fantasmas de 5×4 en el centro (rodeada por el pasillo de _open_center):
            # # D # #      D = puerta (solo fantasmas)
            # s s s #      s = interior, donde aparecen los fantasmas
            # s s s #
            # # # # #
        """
        mid_r, mid_c = self.rows // 2, self.cols // 2
        for dr in range(-1, 3):
            for dc in range(-2, 3):
                self.grid[mid_r + dr][mid_c + dc] = TILE_WALL
        interior = [(mid_c + dc, mid_r + dr) for dr in (0, 1) for dc in (-1, 0, 1)]
        for c, r in interior:
            self.grid[r][c] = TILE_GHOST_SPAWN
        self.grid[mid_r - 1][mid_c] = TILE_GHOST_DOOR
        self.ghost_door = (mid_c, mid_r - 1)
        self.ghost_spawns = [(mid_c - 1, mid_r), (mid_c, mid_r), (mid_c + 1, mid_r),
                             (mid_c, mid_r + 1)]

    def _place_dots(self):
        """Bolitas en todo el mapa libre."""
        if self.num_players == 1:
            # En solitario solo se usa el primer spawn; los demás también llevan bolita
            for c, r in self.player_spawns[1:]:
                self.grid[r][c] = TILE_FLOOR
        reserved = set(self.player_spawns[:1] + self.ghost_spawns)
        if self.giant_berry_pos:
            reserved.add(self.giant_berry_pos)
        self.dot_positions = self._floor_cells(exclude=reserved)
        for c, r in self.dot_positions:
            self.grid[r][c] = TILE_DOT

    def _place_item_boxes(self):
        """Coloca cajas de items distribuidas por el mapa."""
        reserved = set(self.player_spawns + self.ghost_spawns + self.dot_positions)
        free = self._floor_cells(exclude=reserved)

        # Distribuir en cuadrantes
        boxes = []
        q_w, q_h = self.cols // 2, self.rows // 2
        quads = [
            [(c, r) for c, r in free if c < q_w and r < q_h],
            [(c, r) for c, r in free if c >= q_w and r < q_h],
            [(c, r) for c, r in free if c < q_w and r >= q_h],
            [(c, r) for c, r in free if c >= q_w and r >= q_h],
        ]
        # Cantidad según jugadores (2 → 4, 3 → 6, 4 → 8). Se reparten por igual entre
        # los 4 cuartos para que ningún jugador quede lejos de todas; las que sobran
        # (ej. 6 = 4 + 2) van a cualquier lugar del mapa, al azar
        total    = ITEM_BOXES_BY_PLAYERS.get(self.num_players, 8)
        per_quad = total // 4
        for quad in quads:
            random.shuffle(quad)
            boxes.extend(quad[:per_quad])
        resto = [p for p in free if p not in boxes]
        random.shuffle(resto)
        boxes.extend(resto[:total - len(boxes)])

        self.item_boxes = boxes[:total]
        for c, r in self.item_boxes:
            self.grid[r][c] = TILE_ITEM_BOX

    def _place_giant_berry(self):
        """Coloca la baya gigante en el centro del mapa."""
        mid_r, mid_c = self.rows // 2, self.cols // 2
        # Buscar celda libre cercana al centro
        for dr in range(0, self.rows // 2):
            for dc in range(0, self.cols // 2):
                for sign_r, sign_c in [(1,1),(1,-1),(-1,1),(-1,-1)]:
                    r, c = mid_r + dr * sign_r, mid_c + dc * sign_c
                    if self._is_floor(c, r):
                        self.giant_berry_pos = (c, r)
                        return

    # ── Respawn de bolitas ────────────────────────────────────────────────────

    def reset_dots(self):
        """Reactiva todas las bolitas (mitad de partida o reinicio)."""
        for c, r in self.dot_positions:
            self.grid[r][c] = TILE_DOT

    # ── Renderizado ───────────────────────────────────────────────────────────

    def _is_wall(self, c, r):
        return self.tile_at(c, r) == TILE_WALL      # fuera del mapa cuenta como pared

    def _wall_tiles_touching_border(self):
        """Paredes conectadas al borde exterior: llevan línea doble, como en el arcade."""
        from collections import deque
        queue = deque((c, r) for r in range(self.rows) for c in range(self.cols)
                      if (r in (0, self.rows - 1) or c in (0, self.cols - 1))
                      and self._is_wall(c, r))
        seen = set(queue)
        while queue:
            c, r = queue.popleft()
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c + dc, r + dr)
                if (n not in seen and 0 <= n[0] < self.cols and 0 <= n[1] < self.rows
                        and self._is_wall(*n)):
                    seen.add(n)
                    queue.append(n)
        return seen

    def _draw_wall_outline(self, layer, tiles, inset, width):
        """
        Contorno de las paredes a `inset` píxeles del pasillo, con esquinas redondeadas.
        Cada casilla se procesa por cuartos según sus vecinas vertical, horizontal y diagonal.
        """
        ts   = self.tile_px
        half = ts / 2
        rad  = half - inset                  # radio de las esquinas exteriores
        steps = 6

        def arc(cx, cy, r, sx, sy, inward):
            pts = []
            for i in range(steps + 1):
                t = math.pi / 2 * i / steps
                if inward:   # esquina interior: centro en la esquina de la casilla
                    pts.append((cx - sx * r * math.sin(t), cy - sy * r * math.cos(t)))
                else:        # esquina exterior: centro en el centro de la casilla
                    pts.append((cx + sx * r * math.sin(t), cy + sy * r * math.cos(t)))
            pygame.draw.lines(layer, WALL_COLOR, False, pts, width)

        for c, r in tiles:
            cx, cy = c * ts + half, r * ts + half
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                vert  = self._is_wall(c, r + sy)
                horiz = self._is_wall(c + sx, r)
                kx = cx + sx * half          # esquina de la casilla en este cuarto
                ky = cy + sy * half
                if not vert and not horiz:
                    arc(cx, cy, rad, sx, sy, inward=False)
                elif not vert:
                    y = cy + sy * rad
                    pygame.draw.line(layer, WALL_COLOR, (cx, y), (kx, y), width)
                elif not horiz:
                    x = cx + sx * rad
                    pygame.draw.line(layer, WALL_COLOR, (x, cy), (x, ky), width)
                elif not self._is_wall(c + sx, r + sy):
                    arc(kx, ky, inset, sx, sy, inward=True)

    def _wall_layer(self):
        """Imagen con todas las paredes, generada una vez al tamaño de casilla del mapa."""
        if self._wall_cache is None:
            ts    = self.tile_px
            layer = pygame.Surface((self.cols * ts, self.rows * ts), pygame.SRCALPHA)
            width = max(2, round(ts / 12))
            walls = [(c, r) for r in range(self.rows) for c in range(self.cols)
                     if self._is_wall(c, r)]
            self._draw_wall_outline(layer, walls, ts * WALL_INSET, width)
            border = self._wall_tiles_touching_border()
            self._draw_wall_outline(layer, border, ts * (WALL_INSET + WALL_GAP), width)
            self._wall_cache = layer
        return self._wall_cache

    def _fondo(self):
        """Todo lo que no cambia durante la partida (piso, puerta de la casa y paredes)
        dibujado una sola vez. Antes se pintaba casilla por casilla en cada fotograma
        (más de mil rectángulos), y eso le quitaba tiempo al servidor en la PC del host."""
        if self._fondo_cache is None:
            ts    = self.tile_px
            fondo = pygame.Surface((self.cols * ts, self.rows * ts))
            fondo.fill(FLOOR_COLOR)
            h = max(2, round(ts / 8))
            for r in range(self.rows):
                for c in range(self.cols):
                    if self.grid[r][c] == TILE_GHOST_DOOR:
                        fondo.fill(GHOST_DOOR_COLOR, (c * ts, r * ts + (ts - h) // 2, ts, h))
            fondo.blit(self._wall_layer(), (0, 0))
            try:
                fondo = fondo.convert()      # mismo formato que la pantalla: blit más rápido
            except pygame.error:
                pass                         # sin ventana todavía: se usa tal cual
            self._fondo_cache = fondo
        return self._fondo_cache

    def draw(self, surface, camera_x=0, camera_y=0):
        W, H = surface.get_width(), surface.get_height()
        ts   = self.tile_px

        # Rango de tiles visibles (con 1 tile de margen para evitar bordes cortados)
        c_min = max(0, camera_x // ts - 1)
        c_max = min(self.cols, (camera_x + W) // ts + 2)
        r_min = max(0, camera_y // ts - 1)
        r_max = min(self.rows, (camera_y + H) // ts + 2)

        surface.blit(self._fondo(), (-camera_x, -camera_y))

        # Bolitas (lo único del mapa que cambia): como en el arcade, cuadradito de
        # 1/4 de casilla en el centro
        d   = max(2, round(ts / 4))
        off = (ts - d) // 2
        for r in range(r_min, r_max):
            fila = self.grid[r]
            y    = r * ts - camera_y + off
            for c in range(c_min, c_max):
                if fila[c] == TILE_DOT:
                    surface.fill(DOT_COLOR, (c * ts - camera_x + off, y, d, d))

    def draw_giant_berry(self, surface, pos, camera_x=0, camera_y=0):
        """Dibuja la baya gigante en su posición actual."""
        if pos is None:
            return
        ts   = self.tile_px
        c, r = pos
        x = c * ts - camera_x + ts // 2
        y = r * ts - camera_y + ts // 2
        pygame.draw.circle(surface, PURPLE, (x, y), ts // 2 - 2)
        pygame.draw.circle(surface, WHITE, (x, y), ts // 2 - 2, 2)

    # ── Utilidades ────────────────────────────────────────────────────────────

    def tile_at(self, c, r):
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return self.grid[r][c]
        return TILE_WALL

    def set_tile(self, c, r, tile_type):
        if 0 <= r < self.rows and 0 <= c < self.cols:
            self.grid[r][c] = tile_type

    def pixel_to_tile(self, px, py):
        return px // TILE_SIZE, py // TILE_SIZE

    def tile_to_pixel_center(self, c, r):
        return c * TILE_SIZE + TILE_SIZE // 2, r * TILE_SIZE + TILE_SIZE // 2

    def render_pos(self, px, py):
        """Convierte posición física (en TILE_SIZE coords) a posición de render (en tile_px coords)."""
        scale = self.tile_px / TILE_SIZE
        return int(px * scale), int(py * scale)

    def render_radius(self):
        """Radio de entidad escalado para rendering."""
        return max(1, self.tile_px // 2 - 2)
