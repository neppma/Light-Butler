"""Aktualisieren aus dem Panel (29.11.2026, Wunsch von Markus: Exe bauen, Installer holen, installieren war fuer jede kleine
Aenderung beim Freund zu muehsam). Die Exe enthaelt nur Python und die Pakete; die Programme liegen offen in lichtshow/ (hier,
HERE) und unter Windows daneben in helfer/ (Musik-Teil). Dieser Knopf tauscht nur diese Programmdateien gegen den neuesten Stand
auf GitHub (feste Adresse, nur auf Knopfdruck), legt vorher eine Sicherung an (Zurueck mit einem Tipp) und startet neu.

Nie angefasst: Zustandsdateien (*.json, show.conf, backup.conf, fixtures.yaml, homematic.yaml, shows/ ...): dieselben Regeln wie
fuer die Pakete (pakete.PI_SKIP_*). Braucht die neue Fassung ein Python-Paket, das hier fehlt, wird nichts getauscht: dann ist
ein neuer Installer noetig. Nie im Entwicklungsordner (dort git)."""
import ast
import importlib.util
import io
import json
import os
import shutil
import sys
import threading
import time
import urllib.request
import zipfile

import pakete
import version

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "neppma/Light-Butler"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/main/pi/VERSION"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"
MAX_ZIP = 300 * 1024 * 1024
BACKUP_DIR = "update-sicherung"
KEEP = 3
HELPER_PARTS = ("helper", "mixxx_bridge")                    # Musik-Teil unter Windows: <Basis>/helfer/{helper,mixxx_bridge}
MAC_PARTS = ("mixxx_bridge", "helper", "stems")              # am Pi: lichtshow/pakete/mac (Download-Paket fuer den Mac)
DOCS = ("HANDBUCH.md", "MANUAL_EN.md", "TECHNIK.md", "TECHNICAL_EN.md")
HELPER_PID = os.path.expanduser("~/.light-butler-helfer.pid")


def _get(url, timeout=20, limit=MAX_ZIP):
    req = urllib.request.Request(url, headers={"User-Agent": "Light-Butler-Update"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download zu gross")
    return data


DL_TRIES = 3


def zip_ok(data):
    """True, wenn das ZIP vollstaendig und ohne Pruefsummenfehler ist."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return z.testzip() is None
    except (zipfile.BadZipFile, OSError, ValueError, EOFError):
        return False


def dev_checkout(base=HERE):
    """Entwicklungsordner (git): dort nie per Knopf aktualisieren."""
    d = os.path.dirname(base)
    return os.path.exists(os.path.join(d, ".git"))


def remote_version(get=_get):
    d = json.loads(get(VERSION_URL, timeout=10, limit=4096).decode("utf-8"))
    if not isinstance(d, dict) or not d.get("datum"):
        raise ValueError("Stand auf GitHub nicht lesbar")
    return {"datum": str(d["datum"])[:16], "commit": str(d.get("commit") or "")[:20]}


def _imports(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError, ValueError):
        return set()
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.add(n.module.split(".")[0])
    return out


def _py_files(dirs):
    for d in dirs:
        for root, subdirs, files in os.walk(d):
            subdirs[:] = [x for x in subdirs if x not in ("__pycache__", "tests") and not x.startswith(".")]
            for f in files:
                if f.endswith(".py"):
                    yield os.path.join(root, f)


def missing_modules(dirs, have=None):
    """Module, die Programme in dirs importieren und die es hier nicht gibt (weder Programmdatei noch installiertes Paket)."""
    have = have or (lambda name: importlib.util.find_spec(name) is not None)
    files = list(_py_files(dirs))
    local = {os.path.splitext(os.path.basename(p))[0] for p in files}
    for d in dirs:
        for root, subdirs, _f in os.walk(d):
            local |= set(subdirs)
    miss = set()
    for p in files:
        for m in _imports(p) - local:
            try:
                if not have(m):
                    miss.add(m)
            except (ImportError, ValueError):
                miss.add(m)
    return miss


def plan(src_root, base=HERE):
    """[(Quelle im ausgepackten Stand, Ziel hier)] fuer alle Programmdateien. src_root = Ordner mit pi/, mac/, docs/."""
    pi, out = os.path.join(src_root, "pi"), []
    for root, subdirs, files in os.walk(pi):
        rel_root = os.path.relpath(root, pi)
        subdirs[:] = sorted(d for d in subdirs if d not in pakete.PI_SKIP_DIRS and d != "pakete" and not d.startswith("."))
        for name in sorted(files):
            if name.startswith(".") or name.endswith(pakete.PI_SKIP_EXT) or (rel_root == "." and name in pakete.PI_SKIP_FILES):
                continue
            p = os.path.join(root, name)
            out.append((p, os.path.join(base, os.path.relpath(p, pi))))
    for n in DOCS:
        p = os.path.join(src_root, "docs", n)
        if os.path.isfile(p):
            out.append((p, os.path.join(base, n)))
    for n in pakete.STEM_FILES:                               # Pegelkurven-Helfer zum Herunterladen (/helfer/)
        p = os.path.join(src_root, "mac", "stems", n)
        if os.path.isfile(p):
            out.append((p, os.path.join(base, "helfer", n)))
    sib = os.path.join(os.path.dirname(base), "helfer")      # Windows: Musik-Teil neben lichtshow
    if os.path.isfile(os.path.join(sib, "helper", "helper.py")):
        for part in HELPER_PARTS:
            out += _tree(os.path.join(src_root, "mac", part), os.path.join(sib, part))
    pm = os.path.join(base, "pakete", "mac")                  # Pi: Mac-Paket fuer den Download
    if os.path.isdir(pm):
        mi = os.path.join(src_root, "mac", "install_mac.sh")
        if os.path.isfile(mi):
            out.append((mi, os.path.join(pm, "install_mac.sh")))
        for part in MAC_PARTS:
            out += _tree(os.path.join(src_root, "mac", part), os.path.join(pm, part))
    return out


def _tree(src, dst):
    out = []
    for root, subdirs, files in os.walk(src):
        subdirs[:] = sorted(d for d in subdirs if d not in pakete.SKIP_DIRS and not d.startswith("."))
        for name in sorted(files):
            if not name.endswith(pakete.SKIP_EXT) and not name.startswith(".") and not name.endswith(".json"):
                p = os.path.join(root, name)
                out.append((p, os.path.join(dst, os.path.relpath(p, src))))
    return out


def helper_updated(pairs, base=HERE):
    sib = os.path.join(os.path.dirname(base), "helfer") + os.sep
    return any(d.startswith(sib) for _s, d in pairs)


def backups(base=HERE):
    d = os.path.join(base, BACKUP_DIR)
    try:
        return sorted((f for f in os.listdir(d) if f.endswith(".zip")), reverse=True)
    except OSError:
        return []


def _write(dst, data):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".lb-neu"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dst)


class Updater:
    """Ablauf im eigenen Faden; state fuer das Panel. want_restart: die Show startet danach neu."""

    def __init__(self, base=HERE, log=None, get=_get, have=None):
        self.base, self.get, self.have = base, get, have
        self.log = log or (lambda t: None)
        self.state = {"job": "", "msg": "", "remote": None, "local": version.info(base)["text"], "dev": dev_checkout(base),
                      "backups": len(backups(base))}
        self.want_restart = False
        self.lock = threading.Lock()

    def status(self):
        with self.lock:
            return dict(self.state)

    def _set(self, **kw):
        with self.lock:
            self.state.update(kw)

    def busy(self):
        return self.state["job"] in ("check", "run", "undo")

    def start(self, op):
        if self.busy():
            raise ValueError("Laeuft schon")
        if op in ("run", "undo") and self.state["dev"]:
            raise ValueError("Entwicklungsordner: dort mit git aktualisieren")
        fn = {"check": self.check, "run": self.run, "undo": self.undo}.get(op)
        if fn is None:
            raise ValueError("unbekannter Befehl")
        self._set(job=op, msg="")
        threading.Thread(target=self._wrap, args=(fn,), daemon=True).start()

    def _wrap(self, fn):
        try:
            fn()
        except Exception as e:                                  # noqa: BLE001  Fehler nur melden, nie die Show anhalten
            self._set(job="err", msg=str(e)[:300])
            self.log(f"Aktualisieren: {e}")

    def check(self):
        loc = version.info(self.base)
        r = remote_version(self.get)
        newer = r["datum"] > (loc["datum"] or "") if loc.get("src") == "datei" else r["commit"] != loc.get("commit")
        try:
            shown = time.strftime("%d.%m.%Y %H:%M", time.strptime(r["datum"], "%Y-%m-%d %H:%M"))
        except ValueError:
            shown = r["datum"]
        self._set(job="checked", remote=shown + (" · " + r["commit"] if r["commit"] else ""), newer=bool(newer), local=loc["text"],
                  msg="Neuer Stand auf GitHub." if newer else "Du hast den neuesten Stand.")

    def run(self):
        data = None
        for i in range(DL_TRIES):                             # 11.12.2026: Download unterwegs beschaedigt (Bad CRC-32
            self._set(msg="Lade den neuesten Stand von GitHub …" + (" (Versuch %d)" % (i + 1) if i else ""))   # beim Freund)
            got = self.get(ZIP_URL, timeout=120)                # -> pruefen und neu laden, sonst nichts tauschen
            if zip_ok(got):
                data = got
                break
        if data is None:
            raise ValueError("Der Download kam %d-mal beschaedigt an (Netzwerk?). Nichts wurde geaendert, bitte spaeter "
                             "nochmal probieren." % DL_TRIES)
        tmp = os.path.join(os.path.dirname(self.base), ".lb-update-tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                top = sorted({n.split("/")[0] for n in z.namelist() if "/" in n})
                if len(top) != 1:
                    raise ValueError("Download hat eine unerwartete Form")
                for n in z.namelist():                        # nur pi/, mac/, docs/ (keine fremden Pfade)
                    parts = n.split("/")
                    if len(parts) < 3 or parts[1] not in ("pi", "mac", "docs") or ".." in parts or n.endswith("/"):
                        continue
                    z.extract(n, tmp)
            src = os.path.join(tmp, top[0])
            if not os.path.isfile(os.path.join(src, "pi", "show.py")):
                raise ValueError("Im Download fehlt pi/show.py")
            self._set(msg="Pruefe die neuen Programme …")
            sib = os.path.join(os.path.dirname(self.base), "helfer")
            new_dirs = [os.path.join(src, "pi")] + ([os.path.join(src, "mac", p) for p in HELPER_PARTS]
                                                    if os.path.isfile(os.path.join(sib, "helper", "helper.py")) else [])
            old_dirs = [self.base] + ([os.path.join(sib, p) for p in HELPER_PARTS] if os.path.isdir(sib) else [])
            miss = missing_modules(new_dirs, self.have) - missing_modules(old_dirs, self.have)
            if miss:
                raise ValueError("Die neue Fassung braucht Python-Pakete, die hier fehlen (" + ", ".join(sorted(miss))
                                 + "): bitte den neuen Installer holen. Es wurde nichts geaendert.")
            pairs = plan(src, self.base)
            types = None
            fx = os.path.join(src, "pi", "fixtures.yaml")
            if os.path.isfile(fx):
                types = pakete.types_file(open(fx, encoding="utf-8").read())
            self._set(msg="Sichere die bisherigen Programme …")
            self._backup([d for _s, d in pairs] + [os.path.join(self.base, "geraetetypen.yaml")])
            self._set(msg="Tausche die Programme …")
            for s, d in pairs:
                with open(s, "rb") as f:
                    _write(d, f.read())
            if types is not None:
                _write(os.path.join(self.base, "geraetetypen.yaml"), types.encode("utf-8"))
            self.helper = helper_updated(pairs, self.base)
            new = version.info(self.base)["text"]
            self.log(f"Aktualisiert auf {new} ({len(pairs)} Dateien), Neustart")
            self._set(job="done", msg=f"Aktualisiert auf {new}. Der Light-Butler startet neu …", local=new, backups=len(backups(self.base)))
            self.want_restart = True
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _backup(self, paths):
        d = os.path.join(self.base, BACKUP_DIR)
        os.makedirs(d, exist_ok=True)
        root = os.path.dirname(self.base)
        name = os.path.join(d, "sicherung-" + time.strftime("%Y%m%d-%H%M%S") + ".zip")
        with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("STAND.txt", version.info(self.base)["text"])
            for p in paths:
                if os.path.isfile(p):
                    z.write(p, os.path.relpath(p, root))
        for old in backups(self.base)[KEEP:]:
            try:
                os.remove(os.path.join(d, old))
            except OSError:
                pass

    def undo(self):
        b = backups(self.base)
        if not b:
            raise ValueError("Keine Sicherung da")
        root = os.path.dirname(self.base)
        with zipfile.ZipFile(os.path.join(self.base, BACKUP_DIR, b[0])) as z:
            stand = z.read("STAND.txt").decode("utf-8", "replace") if "STAND.txt" in z.namelist() else "?"
            for n in z.namelist():
                if n == "STAND.txt" or ".." in n.split("/") or n.endswith("/"):
                    continue
                _write(os.path.join(root, n), z.read(n))
                self.helper = getattr(self, "helper", False) or n.startswith("helfer/")
        os.remove(os.path.join(self.base, BACKUP_DIR, b[0]))
        self.log(f"Zurueck auf {stand}, Neustart")
        self._set(job="done", msg=f"Zurueck auf {stand}. Der Light-Butler startet neu …", local=stand, backups=len(backups(self.base)))
        self.want_restart = True


def stop_helper(pidfile=HELPER_PID, kill=None):
    """Musik-Teil (Helfer) beenden, damit er nach dem Neustart mit den neuen Programmen startet."""
    import signal
    try:
        with open(pidfile) as f:
            pid = int(f.read().strip() or 0)
        if pid > 0 and pid != os.getpid():
            (kill or os.kill)(pid, signal.SIGTERM)          # unter Windows: TerminateProcess
            return True
    except (OSError, ValueError):
        pass
    return False
