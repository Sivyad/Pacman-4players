"""Opciones del jugador que se guardan entre partidas (config.json, junto al juego).

settings.py tiene los valores por defecto del juego y no se modifica; lo que cada jugador
cambia en el menú Configuración se guarda aquí. Si el archivo no existe o está dañado,
se usan los valores por defecto sin romper el juego.
"""

import json
import os
import sys
from settings import VOLUMEN_MUSICA, VOLUMEN_EFECTOS

# Como .exe (PyInstaller) se guarda junto al ejecutable; como .py, junto al código.
if getattr(sys, "frozen", False):
    _CARPETA = os.path.dirname(sys.executable)
else:
    _CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA = os.path.join(_CARPETA, "config.json")

POR_DEFECTO = {
    "volumen_musica":    VOLUMEN_MUSICA,
    "volumen_efectos":   VOLUMEN_EFECTOS,
    "pantalla_completa": False,
    "nombre":            "",
}


def cargar():
    datos = dict(POR_DEFECTO)
    try:
        with open(RUTA, encoding="utf-8") as f:
            guardado = json.load(f)
        for clave, valor in guardado.items():
            # Solo claves conocidas y del mismo tipo que el valor por defecto
            if clave in POR_DEFECTO and isinstance(valor, type(POR_DEFECTO[clave])
                                                   if not isinstance(POR_DEFECTO[clave], float)
                                                   else (int, float)):
                datos[clave] = valor
    except (OSError, ValueError):
        pass
    datos["volumen_musica"]  = max(0.0, min(1.0, float(datos["volumen_musica"])))
    datos["volumen_efectos"] = max(0.0, min(1.0, float(datos["volumen_efectos"])))
    datos["nombre"]          = str(datos["nombre"])[:20]
    return datos


def guardar(datos):
    try:
        with open(RUTA, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except OSError:
        pass        # sin permiso de escritura: el juego sigue, solo no se recuerda
