"""Le vrai horoscope du Bélier du jour, pris sur AsiaFlash (leur flux RSS public).

On ne le télécharge qu'une fois par jour : il est gardé en mémoire jusqu'au lendemain.
"""
import html
import re
from datetime import date

import requests

FLUX = "https://www.asiaflash.com/horoscope/rss_horojour_belier.xml"
SOURCE = "https://www.asiaflash.com/horoscope/horoscope-belier.html"

_memoire = {"jour": None, "valeur": None}


def _texte(fragment):
    fragment = re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    return " ".join(html.unescape(fragment).split())


def _lire():
    r = requests.get(FLUX, timeout=8, headers={"User-Agent": "Mozilla/5.0 (Isa-Zen)"})
    r.raise_for_status()
    xml = r.content.decode("iso-8859-1")
    item = re.search(r"<item>(.*?)</item>", xml, re.S).group(1)
    titre = _texte(re.search(r"<title>(.*?)</title>", item, re.S).group(1))
    description = html.unescape(re.search(r"<description>(.*?)</description>", item, re.S).group(1))
    # « <b>Horoscope Bélier - Amour</b><br> texte… » → [("Amour", "texte…"), …]
    morceaux = re.split(r"<b>\s*Horoscope [^<-]+-\s*([^<]+?)\s*</b>", description)
    rubriques = []
    for i in range(1, len(morceaux) - 1, 2):
        nom = morceaux[i].strip()
        texte = _texte(morceaux[i + 1].split("<center", 1)[0].split("<a ", 1)[0])
        if texte:
            rubriques.append({"nom": nom, "texte": texte})
    if not rubriques:
        raise ValueError("horoscope vide")
    return {"titre": titre.replace("Horoscope ", "", 1), "rubriques": rubriques, "source": SOURCE}


def du_jour():
    """L'horoscope du Bélier d'aujourd'hui, ou None si le site ne répond pas."""
    aujourd_hui = date.today()
    if _memoire["jour"] == aujourd_hui and _memoire["valeur"]:
        return _memoire["valeur"]
    try:
        valeur = _lire()
    except Exception:
        return _memoire["valeur"]   # celui d'hier plutôt que rien (ou None)
    _memoire.update(jour=aujourd_hui, valeur=valeur)
    return valeur
