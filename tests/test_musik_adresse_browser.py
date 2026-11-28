"""Vorhoeren, wenn der Musik-Teil am selben Rechner wie der Light-Butler laeuft (28.11.2026, Windows beim Freund: "Musikquelle
nicht erreichbar"): der Light-Butler kennt ihn als 127.0.0.1; der Browser bekommt stattdessen die Adresse, unter der er das
Panel geoeffnet hat. Andere Adressen bleiben, ebenso Aufrufe am Light-Butler selbst."""
import types

from _common import check, finish

from showman import api


def h(host):
    return types.SimpleNamespace(headers={"Host": host})


d = {"music": "http://127.0.0.1:9025", "n": 3}
check(api.browser_music(h("192.168.10.80:8080"), d) == {"music": "http://192.168.10.80:9025", "n": 3}, "127.0.0.1 -> Adresse des Panels")
check(api.browser_music(h("lightbutler.local:8080"), {"music": "http://localhost:9025"})["music"] == "http://lightbutler.local:9025", "auch localhost und Namen")
check(api.browser_music(h("127.0.0.1:8080"), d) == d, "Browser am selben Rechner: bleibt 127.0.0.1")
check(api.browser_music(h("192.168.10.80:8080"), {"music": "http://192.168.1.50:9025"})["music"] == "http://192.168.1.50:9025", "anderer Musik-Rechner: unveraendert")
check(api.browser_music(h("x y;z"), d) == d and api.browser_music(h(""), d) == d, "seltsamer Host: unveraendert")
check(api.browser_music(h("[fe80::1]:8080"), d)["music"] == "http://[fe80::1]:9025", "IPv6")
check(api.browser_music(h("a:8080"), [1, 2]) == [1, 2] and api.browser_music(h("a:8080"), {"music": True}) == {"music": True}, "andere Antworten unberuehrt")
sent = []
api._json(types.SimpleNamespace(headers={"Host": "192.168.10.80:8080"}, _send=lambda c, b, t: sent.append(b)), d)
check(b'"http://192.168.10.80:9025"' in sent[0], "jede JSON-Antwort an den Browser")
finish("test_musik_adresse_browser")
