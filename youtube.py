"""Lecture de YouTube : playlists, chaînes et vidéos, sans clé ni compte.

On utilise yt-dlp en mode « liste seulement » (il ne télécharge rien), et la petite
page « oEmbed » de YouTube pour une vidéo seule.
"""
import re
import time
import xml.etree.ElementTree as ET

import requests
import yt_dlp

try:  # certificats Windows (sur l'ordinateur) ; inutile sur Render
    import pip_system_certs.wrapt_requests  # noqa: F401
except Exception:
    pass

ENTETES = {"Accept-Language": "fr-FR,fr;q=0.9"}
OPTIONS = {
    "extract_flat": "in_playlist",
    "quiet": True,
    "no_warnings": True,
    "skip_download": True,
    "extractor_args": {"youtube": {"lang": ["fr"]}},
    "http_headers": ENTETES,
}


class ErreurYouTube(Exception):
    pass


# ---------- Comprendre un lien collé ----------

def id_video(texte):
    """Trouve l'identifiant (11 caractères) d'une vidéo dans un lien, ou None."""
    texte = texte.strip()
    if re.fullmatch(r"[\w-]{11}", texte):
        return texte
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([\w-]{11})", texte)
    return m.group(1) if m else None


def id_playlist(texte):
    m = re.search(r"[?&]list=([\w-]+)", texte)
    if m:
        return m.group(1)
    if re.fullmatch(r"(PL|UU|OL|FL)[\w-]{10,}", texte.strip()):
        return texte.strip()
    return None


def lien_chaine(texte):
    """Ramène un lien de chaîne à sa forme simple (https://www.youtube.com/@nom), ou None."""
    texte = texte.strip()
    if re.fullmatch(r"@[\w.\-]+", texte):
        return "https://www.youtube.com/" + texte
    m = re.search(r"youtube\.com/(@[^/?#]+|channel/UC[\w-]{22}|c/[^/?#]+|user/[^/?#]+)", texte)
    return "https://www.youtube.com/" + m.group(1) if m else None


def type_de_lien(texte):
    if id_playlist(texte) and not re.search(r"[?&]list=(RD|LL|WL)", texte):
        return "playlist"
    if id_video(texte):
        return "video"
    if lien_chaine(texte):
        return "chaine"
    return None


# ---------- Lecture ----------

def _lire(url, debut=1, fin=None):
    options = dict(OPTIONS)
    if fin:
        options["playlist_items"] = f"{debut}-{fin}"
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            return ydl.extract_info(url, download=False)
    except Exception as e:  # yt-dlp a beaucoup de sortes d'erreurs
        message = str(e).replace("ERROR: ", "")
        if "does not exist" in message or "404" in message:
            raise ErreurYouTube("Ce lien ne mène à rien sur YouTube (playlist privée ou supprimée ?).")
        raise ErreurYouTube("YouTube n'a pas répondu comme prévu : " + message[:200])


def _video(entree, chaine=None):
    vid = entree.get("id")
    if not vid or not re.fullmatch(r"[\w-]{11}", vid):
        return None
    titre = (entree.get("title") or "").strip()
    if not titre or titre in ("[Private video]", "[Deleted video]", "[Vidéo privée]", "[Vidéo supprimée]"):
        return None
    return {
        "id": vid,
        "titre": titre,
        "duree": int(entree.get("duration") or 0),
        "chaine": entree.get("channel") or (chaine or {}).get("nom") or "",
        "chaine_id": entree.get("channel_id") or (chaine or {}).get("id") or "",
    }


def _avatar(info):
    """La photo ronde de la chaîne, si YouTube la donne."""
    vignettes = info.get("thumbnails") or []
    for v in vignettes:
        if v.get("id") == "avatar_uncropped":
            return v.get("url", "")
    carrees = [v for v in vignettes if v.get("width") and v.get("width") == v.get("height")]
    if carrees:
        return max(carrees, key=lambda v: v["width"]).get("url", "")
    return ""


def lire_playlist(playlist_id, maximum=1000):
    info = _lire(f"https://www.youtube.com/playlist?list={playlist_id}", 1, maximum)
    chaine = {
        "id": info.get("channel_id") or "",
        "nom": info.get("channel") or info.get("uploader") or "",
        "url": info.get("channel_url") or info.get("uploader_url") or "",
    }
    videos = [v for v in (_video(e, chaine) for e in info.get("entries") or []) if v]
    return {"titre": info.get("title") or "Playlist", "playlist_id": playlist_id, "chaine": chaine, "videos": videos}


def lire_chaine(url, debut=1, fin=100):
    """Les vidéos d'une chaîne, des plus récentes aux plus anciennes."""
    url = url.rstrip("/")
    for fin_url in ("/videos", "/shorts", "/streams", "/featured", "/playlists"):
        if url.endswith(fin_url):
            url = url[: -len(fin_url)]
    info = _lire(url + "/videos", debut, fin)
    chaine = {
        "id": info.get("channel_id") or "",
        "nom": info.get("channel") or info.get("uploader") or "",
        "url": "https://www.youtube.com/" + info["uploader_id"] if (info.get("uploader_id") or "").startswith("@")
        else (info.get("channel_url") or url),
        "avatar": _avatar(info),
    }
    videos = [v for v in (_video(e, chaine) for e in info.get("entries") or []) if v]
    return {"titre": chaine["nom"], "chaine": chaine, "videos": videos}


def lire_playlists_chaine(url, maximum=200):
    """Les playlists publiques d'une chaîne : [{"id", "titre"}], dans l'ordre de la chaîne."""
    url = url.rstrip("/")
    for fin_url in ("/videos", "/shorts", "/streams", "/featured", "/playlists"):
        if url.endswith(fin_url):
            url = url[: -len(fin_url)]
    info = _lire(url + "/playlists", 1, maximum)
    playlists = []
    for e in info.get("entries") or []:
        pid = e.get("id") or ""
        if re.fullmatch(r"(PL|OL)[\w-]{10,}", pid):
            playlists.append({"id": pid, "titre": (e.get("title") or "Playlist").strip()})
    return playlists


def lire_video(video_id):
    """Une vidéo seule : titre et chaîne grâce à oEmbed (rapide et fiable)."""
    try:
        r = requests.get("https://www.youtube.com/oembed",
                         params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
                         headers=ENTETES, timeout=10)
    except requests.RequestException:
        raise ErreurYouTube("YouTube ne répond pas, réessaie dans un instant.")
    if r.status_code != 200:
        raise ErreurYouTube("Cette vidéo est introuvable (privée ou supprimée ?).")
    d = r.json()
    chaine = {"id": "", "nom": d.get("author_name", ""), "url": d.get("author_url", "")}
    video = {"id": video_id, "titre": d.get("title", ""), "duree": 0,
             "chaine": chaine["nom"], "chaine_id": ""}
    return {"titre": video["titre"], "chaine": chaine, "videos": [video]}


def analyser(lien):
    """Lit n'importe quel lien collé : playlist, vidéo ou chaîne."""
    sorte = type_de_lien(lien)
    if sorte == "playlist":
        resultat = lire_playlist(id_playlist(lien))
    elif sorte == "video":
        resultat = lire_video(id_video(lien))
    elif sorte == "chaine":
        resultat = lire_chaine(lien_chaine(lien))
    else:
        raise ErreurYouTube("Je ne reconnais pas ce lien. Colle un lien de playlist, de vidéo ou de chaîne YouTube.")
    resultat["sorte"] = sorte
    return resultat


def flux_rss(chaine_id):
    """Secours : les 15 dernières vidéos d'une chaîne par le flux RSS (toujours ouvert)."""
    if not chaine_id:
        return []
    r = requests.get("https://www.youtube.com/feeds/videos.xml", params={"channel_id": chaine_id},
                     headers=ENTETES, timeout=10)
    if r.status_code != 200:
        return []
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    racine = ET.fromstring(r.content)
    videos = []
    for e in racine.findall("a:entry", ns):
        vid = e.findtext("yt:videoId", default="", namespaces=ns)
        if vid:
            videos.append({"id": vid, "titre": e.findtext("a:title", default="", namespaces=ns),
                           "duree": 0, "chaine": "", "chaine_id": chaine_id})
    return videos


# ---------- Petite mémoire pour ne pas redemander sans arrêt à YouTube ----------

_memoire = {}
DUREE_MEMOIRE = 3 * 3600


def en_memoire(cle, fabrique, forcer=False):
    maintenant = time.time()
    if not forcer and cle in _memoire and maintenant - _memoire[cle][0] < DUREE_MEMOIRE:
        return _memoire[cle][1]
    valeur = fabrique()
    _memoire[cle] = (maintenant, valeur)
    return valeur
