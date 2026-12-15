"""Où sont rangées les vidéos d'Isa-Zen.

En ligne : dans une base Neon (variable DATABASE_URL sur Render), car Render efface
les fichiers à chaque mise à jour.
Sur l'ordinateur, sans DATABASE_URL : dans le petit fichier « videos.db ».

Rangement :  créateur (une chaîne YouTube)  >  catégorie (souvent une playlist)  >  vidéos

La toute première fois, la base est remplie avec les vidéos de data.py.
Ensuite data.py n'est plus lu : on ajoute les vidéos depuis le site.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "")
FICHIER_LOCAL = Path(__file__).parent / "videos.db"


@contextmanager
def _connexion():
    if DATABASE_URL:
        import psycopg
        cx = psycopg.connect(DATABASE_URL)
    else:
        cx = sqlite3.connect(FICHIER_LOCAL)
    try:
        yield cx
        cx.commit()
    finally:
        cx.close()


def _sql(requete):
    """Les deux bases n'écrivent pas les « trous » pareil : ? pour SQLite, %s pour Neon."""
    return requete.replace("?", "%s") if DATABASE_URL else requete


def _faire(requete, valeurs=()):
    with _connexion() as cx:
        cur = cx.execute(_sql(requete), valeurs)
        try:
            return cur.fetchall()
        except Exception:
            return []


def initialiser(graine=None):
    """Crée les tables, et les remplit avec `graine` (le contenu de data.py) si elles sont vides."""
    cle = "SERIAL PRIMARY KEY" if DATABASE_URL else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with _connexion() as cx:
        cx.execute(f"""CREATE TABLE IF NOT EXISTS personnes (
            id {cle}, nom TEXT NOT NULL, chaine_id TEXT NOT NULL DEFAULT '',
            chaine_url TEXT NOT NULL DEFAULT '', avatar TEXT NOT NULL DEFAULT '')""")
        cx.execute(f"""CREATE TABLE IF NOT EXISTS categories (
            id {cle}, personne_id INTEGER NOT NULL, nom TEXT NOT NULL,
            playlist_id TEXT NOT NULL DEFAULT '', suivie INTEGER NOT NULL DEFAULT 0)""")
        # rang : l'ordre d'affichage dans la catégorie (les plus petits en premier)
        cx.execute(f"""CREATE TABLE IF NOT EXISTS videos (
            id {cle}, video_id TEXT NOT NULL, categorie_id INTEGER NOT NULL,
            titre TEXT NOT NULL DEFAULT '', duree INTEGER NOT NULL DEFAULT 0,
            rang INTEGER NOT NULL DEFAULT 0,
            UNIQUE (video_id, categorie_id))""")
        cx.execute("""CREATE TABLE IF NOT EXISTS ignorees (
            personne_id INTEGER NOT NULL, video_id TEXT NOT NULL,
            PRIMARY KEY (personne_id, video_id))""")
    if graine and not _faire("SELECT id FROM personnes LIMIT 1"):
        _semer(graine)


def _semer(graine):
    """{créateur: {catégorie: [{"id", "titre"}, …]}} → la base, dans le même ordre."""
    for nom, categories in graine.items():
        pid = creer_personne(nom)
        for nom_cat, videos in categories.items():
            cid = creer_categorie(pid, nom_cat)
            with _connexion() as cx:
                vus = set()
                for rang, v in enumerate(videos):
                    vid = (v or {}).get("id", "")
                    if not vid or vid in vus:
                        continue
                    vus.add(vid)
                    cx.execute(_sql("INSERT INTO videos (video_id, categorie_id, titre, rang) VALUES (?, ?, ?, ?)"),
                               (vid, cid, (v.get("titre") or "")[:500], rang))


# ---------- Lire tout ----------

def tout():
    """Tout le contenu du site, dans l'ordre, prêt à envoyer à la page."""
    personnes = _faire("SELECT id, nom, chaine_id, chaine_url, avatar FROM personnes ORDER BY id")
    categories = _faire("SELECT id, personne_id, nom, playlist_id, suivie FROM categories ORDER BY id")
    videos = _faire("SELECT id, video_id, categorie_id, titre, duree FROM videos ORDER BY rang, id")
    par_cat = {}
    for id_, vid, cat, titre, duree in videos:
        par_cat.setdefault(cat, []).append({"n": id_, "id": vid, "titre": titre, "duree": duree})
    par_personne = {}
    for id_, pid, nom, pl, suivie in categories:
        par_personne.setdefault(pid, []).append({
            "id": id_, "nom": nom, "playlist_id": pl, "suivie": bool(suivie), "videos": par_cat.get(id_, [])})
    return [{"id": id_, "nom": nom, "chaine_id": cid, "chaine_url": url, "avatar": av,
             "categories": par_personne.get(id_, [])}
            for id_, nom, cid, url, av in personnes]


def personne(numero):
    lignes = _faire("SELECT id, nom, chaine_id, chaine_url, avatar FROM personnes WHERE id = ?", (numero,))
    if not lignes:
        return None
    id_, nom, cid, url, av = lignes[0]
    cats = _faire("SELECT id, nom, playlist_id, suivie FROM categories WHERE personne_id = ? ORDER BY id", (numero,))
    return {"id": id_, "nom": nom, "chaine_id": cid, "chaine_url": url, "avatar": av,
            "categories": [{"id": c, "nom": n, "playlist_id": p, "suivie": bool(s)} for c, n, p, s in cats]}


def videos_de(personne_id):
    """Tous les identifiants de vidéos déjà rangées chez ce créateur."""
    return {v for (v,) in _faire("""SELECT v.video_id FROM videos v JOIN categories c ON c.id = v.categorie_id
                                    WHERE c.personne_id = ?""", (personne_id,))}


def ignorees_de(personne_id):
    return {v for (v,) in _faire("SELECT video_id FROM ignorees WHERE personne_id = ?", (personne_id,))}


# ---------- Ajouter ----------

def trouver_personne(chaine_id="", chaine_url="", nom=""):
    """Retrouve un créateur déjà là, par sa chaîne (ou son nom)."""
    for id_, cid, url in _faire("SELECT id, chaine_id, chaine_url FROM personnes"):
        if chaine_id and cid == chaine_id:
            return id_
        if chaine_url and url and url.rstrip("/").lower() == chaine_url.rstrip("/").lower():
            return id_
    if nom:
        for id_, n in _faire("SELECT id, nom FROM personnes"):
            if n.strip().lower() == nom.strip().lower():
                return id_
    return None


def creer_personne(nom, chaine_id="", chaine_url="", avatar=""):
    lignes = _faire("INSERT INTO personnes (nom, chaine_id, chaine_url, avatar) VALUES (?, ?, ?, ?) RETURNING id",
                    (nom, chaine_id, chaine_url, avatar))
    return lignes[0][0]


def completer_personne(numero, chaine_id="", chaine_url="", avatar=""):
    """Note la chaîne d'un créateur quand on l'apprend (sans écraser ce qui est déjà su)."""
    if chaine_id:
        _faire("UPDATE personnes SET chaine_id = ? WHERE id = ? AND chaine_id = ''", (chaine_id, numero))
    if chaine_url:
        _faire("UPDATE personnes SET chaine_url = ? WHERE id = ? AND chaine_url = ''", (chaine_url, numero))
    if avatar:
        _faire("UPDATE personnes SET avatar = ? WHERE id = ?", (avatar, numero))


def lien_chaine_lisible(numero, chaine_url):
    _faire("UPDATE personnes SET chaine_url = ? WHERE id = ?", (chaine_url, numero))


def creer_categorie(personne_id, nom, playlist_id="", suivie=False):
    lignes = _faire("INSERT INTO categories (personne_id, nom, playlist_id, suivie) VALUES (?, ?, ?, ?) RETURNING id",
                    (personne_id, nom, playlist_id, int(suivie)))
    return lignes[0][0]


def suivre_playlist(categorie_id, playlist_id):
    _faire("UPDATE categories SET playlist_id = ?, suivie = 1 WHERE id = ?", (playlist_id, categorie_id))


def _premier_rang(categorie_id):
    lignes = _faire("SELECT MIN(rang) FROM videos WHERE categorie_id = ?", (categorie_id,))
    return lignes[0][0] if lignes and lignes[0][0] is not None else 0


def ajouter_videos(categorie_id, videos):
    """Ajoute les vidéos en haut de la catégorie, dans l'ordre donné (les déjà là sont passées).
    Rend le nombre ajouté."""
    deja = {v for (v,) in _faire("SELECT video_id FROM videos WHERE categorie_id = ?", (categorie_id,))}
    nouvelles = []
    for v in videos:
        if v["id"] not in deja:
            deja.add(v["id"])
            nouvelles.append(v)
    debut = _premier_rang(categorie_id) - len(nouvelles)
    with _connexion() as cx:
        for i, v in enumerate(nouvelles):
            cx.execute(_sql("INSERT INTO videos (video_id, categorie_id, titre, duree, rang) VALUES (?, ?, ?, ?, ?)"),
                       (v["id"], categorie_id, (v.get("titre") or "")[:500], int(v.get("duree") or 0), debut + i))
    return len(nouvelles)


def ignorer(personne_id, video_ids):
    with _connexion() as cx:
        for vid in video_ids:
            cx.execute(_sql("""INSERT INTO ignorees (personne_id, video_id) VALUES (?, ?)
                               ON CONFLICT DO NOTHING"""), (personne_id, vid))


def ne_plus_ignorer(personne_id):
    _faire("DELETE FROM ignorees WHERE personne_id = ?", (personne_id,))


# ---------- Ranger : renommer, déplacer, supprimer ----------

def renommer_personne(numero, nom):
    _faire("UPDATE personnes SET nom = ? WHERE id = ?", (nom, numero))


def changer_chaine(numero, chaine_id, chaine_url, avatar=""):
    _faire("UPDATE personnes SET chaine_id = ?, chaine_url = ?, avatar = ? WHERE id = ?",
           (chaine_id, chaine_url, avatar, numero))


def supprimer_personne(numero):
    with _connexion() as cx:
        cx.execute(_sql("DELETE FROM videos WHERE categorie_id IN (SELECT id FROM categories WHERE personne_id = ?)"),
                   (numero,))
        cx.execute(_sql("DELETE FROM categories WHERE personne_id = ?"), (numero,))
        cx.execute(_sql("DELETE FROM ignorees WHERE personne_id = ?"), (numero,))
        cx.execute(_sql("DELETE FROM personnes WHERE id = ?"), (numero,))


def renommer_categorie(numero, nom):
    _faire("UPDATE categories SET nom = ? WHERE id = ?", (nom, numero))


def arreter_suivi(numero):
    _faire("UPDATE categories SET suivie = 0 WHERE id = ?", (numero,))


def supprimer_categorie(numero):
    with _connexion() as cx:
        cx.execute(_sql("DELETE FROM videos WHERE categorie_id = ?"), (numero,))
        cx.execute(_sql("DELETE FROM categories WHERE id = ?"), (numero,))


def deplacer_video(numero, categorie_id):
    lignes = _faire("SELECT video_id FROM videos WHERE id = ?", (numero,))
    if not lignes:
        return
    deja = _faire("SELECT id FROM videos WHERE video_id = ? AND categorie_id = ?", (lignes[0][0], categorie_id))
    if deja:  # déjà dans la catégorie d'arrivée : on retire juste celle-ci
        _faire("DELETE FROM videos WHERE id = ?", (numero,))
    else:
        _faire("UPDATE videos SET categorie_id = ?, rang = ? WHERE id = ?",
               (categorie_id, _premier_rang(categorie_id) - 1, numero))


def supprimer_video(numero):
    """Retire une vidéo d'une catégorie. Si elle n'est plus nulle part chez ce créateur,
    on la note « pas intéressée » pour qu'elle ne revienne pas dans « Autres vidéos »."""
    lignes = _faire("""SELECT v.video_id, c.personne_id FROM videos v JOIN categories c ON c.id = v.categorie_id
                       WHERE v.id = ?""", (numero,))
    _faire("DELETE FROM videos WHERE id = ?", (numero,))
    for vid, pid in lignes:
        if vid not in videos_de(pid):
            ignorer(pid, [vid])


def retirer_du_site(video_id):
    """Retire une vidéo partout sur le site (toutes ses catégories), sans qu'elle revienne."""
    pids = {pid for (pid,) in _faire("""SELECT DISTINCT c.personne_id FROM videos v
                                        JOIN categories c ON c.id = v.categorie_id WHERE v.video_id = ?""", (video_id,))}
    _faire("DELETE FROM videos WHERE video_id = ?", (video_id,))
    for pid in pids:
        ignorer(pid, [video_id])
    return len(pids)
