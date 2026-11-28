"""Hinweis, wie man ffmpeg nachinstalliert (28.11.2026, Wunsch von Markus nach dem Surface eines Freundes): dieselbe kurze
Anleitung in allen Fehlermeldungen des Musik-Rechners, passend zum Betriebssystem. Das Panel zeigt die ausfuehrliche
Fassung (SM.ffmpegHelp in core.js) anhand von "os" im Status."""
import sys

WIN_CMD = "winget install --id Gyan.FFmpeg -e"
MAC_CMD = "brew install ffmpeg"
LINUX_CMD = "sudo apt install ffmpeg"


def command(platform=None):
    p = platform or sys.platform
    return WIN_CMD if p == "win32" else MAC_CMD if p == "darwin" else LINUX_CMD


def missing(platform=None):
    """Kurze Meldung fuer Fehlertexte: was fehlt und der eine Befehl, mit dem es kommt."""
    p = platform or sys.platform
    if p == "win32":
        return ("ffmpeg fehlt am Musik-Rechner. PowerShell öffnen (rechte Maustaste aufs Startsymbol → Terminal), "
                f"{WIN_CMD} eingeben, danach ab- und wieder anmelden")
    if p == "darwin":
        return f"ffmpeg fehlt am Mac. Im Terminal: {MAC_CMD} (braucht Homebrew, brew.sh)"
    return f"ffmpeg fehlt. Im Terminal: {LINUX_CMD}"
