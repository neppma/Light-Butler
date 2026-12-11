"""CCU ohne Adresse (11.12.2026, Freund ohne CCU: Hinweis 'CCU fehlt'): ohne eingetragene Adresse wird sie nicht geprueft
und nicht als fehlend gemeldet."""
import inspect

from _common import check, finish

import webpanel

src = inspect.getsource(webpanel._watch_hosts)
check('show.home.ccu.get("host") or "").strip()' in src, "CCU nur mit eingetragener Adresse in der Erreichbarkeits-Pruefung")
finish("test_ccu_ohne_adresse")
