"""Pfad-Helfer fuer Mac und Windows.

Am Mac/Linux sind alle Funktionen genau die alten Ausdruecke (Trenner "/").
Unter Windows werden Backslashes zu "/" (Windows nimmt beide), damit Vergleiche
wie startswith(root + "/") und rel.split("/") auch dort stimmen.
"""
import os
import sys

WIN = sys.platform == "win32"


def norm(p):
    """Windows: Backslash -> "/"; sonst unveraendert."""
    if WIN and isinstance(p, str):
        return p.replace("\\", "/")
    return p


def native(p):
    """Windows: Trenner wie im System (os.path.normpath); sonst unveraendert."""
    return os.path.normpath(p) if WIN and p else p


LONG = 240                                  # ab dieser Laenge die Windows-Schreibweise fuer lange Pfade (Grenze 260)


def io(p, win=None):
    """Pfad zum Oeffnen und Pruefen. Windows (28.11.2026, MP3 mit sehr langem Namen beim Freund fehlte): ab LONG Zeichen mit
    dem Vorsatz \\\\?\\, sonst scheitern Programme an der alten 260-Zeichen-Grenze. Mac/Linux und kurze Pfade: unveraendert."""
    if not (WIN if win is None else win) or not isinstance(p, str) or len(p) < LONG or p.startswith("\\\\?\\"):
        return p
    a = os.path.normpath(p) if (WIN if win is None else win) and WIN else p.replace("/", "\\")
    if a.startswith("\\\\?\\"):                          # schon mit Vorsatz, nur mit "/" geschrieben (file_check._pn)
        return a
    if a.startswith("\\\\"):                              # Netzlaufwerk \\server\freigabe\...
        return "\\\\?\\UNC\\" + a[2:]
    return "\\\\?\\" + a


BUSY_TRIES = 6                              # Windows: so oft versuchen, wenn eine Datei noch offen ist (29.11.2026)
BUSY_WAIT_S = 0.5
BUSY_MSG = ("Datei ist noch geöffnet (zum Beispiel beim Vorhören oder in einem anderen Programm). "
            "Wiedergabe stoppen, kurz warten und nochmal versuchen.")


class FileBusy(OSError):
    """Windows: Datei laesst sich nicht verschieben, weil ein Programm sie offen hat (WinError 32)."""


def rename(src, dst, win=None, tries=None, sleep=None):
    """os.rename mit langen Windows-Pfaden (io). Windows: eine geoeffnete Datei (PermissionError, WinError 32) laesst sich nicht
    verschieben; dann einige Male kurz warten (das Vorhoeren gibt sie gleich frei), sonst FileBusy mit klarer Meldung.
    Mac/Linux: genau os.rename."""
    import time
    w = WIN if win is None else win
    if not w:
        return os.rename(src, dst)
    n = BUSY_TRIES if tries is None else tries
    for k in range(n):
        try:
            return os.rename(io(src, w), io(dst, w))
        except FileNotFoundError:
            raise
        except PermissionError as e:
            if k == n - 1:
                raise FileBusy(BUSY_MSG) from e
            (sleep or time.sleep)(BUSY_WAIT_S)


def under(p, root):
    """p liegt in root (nicht root selbst)."""
    return bool(root) and norm(p).startswith(norm(root) + "/")


def rel(p, root):
    """Relativer Pfad mit "/" wenn p in root liegt, sonst p."""
    return norm(p)[len(norm(root)) + 1:] if under(p, root) else p


def sibling(path, name):
    """Anderer Dateiname im selben Ordner; unter Windows bleibt die Schreibweise des Pfads (Trenner) erhalten."""
    if WIN:
        return path[:max(path.rfind("/"), path.rfind("\\")) + 1] + name
    return os.path.join(os.path.dirname(path), name)


def relpath(p, root):
    """os.path.relpath, immer mit "/"."""
    return norm(os.path.relpath(p, root))


DATA_NAME = "Light-Butler-Daten"        # gemeinsame Ablage von Mixxx-App und Helfer


def daten(home=None):
    """Datenordner von Helfer und Bruecke: S2L_DATA, sonst ~/Light-Butler-Daten."""
    env = os.environ.get("S2L_DATA")
    if env:
        return env
    return os.path.join(home or os.path.expanduser("~"), DATA_NAME)
