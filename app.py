from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from deep_translator import GoogleTranslator
import requests
from datetime import datetime, date
import random
import os
import secrets
from datetime import timedelta
from data import VIDEOS_DATA
import base
import youtube
from youtube import ErreurYouTube

# On importe la liste complète des 87 cartes depuis notre nouveau fichier
from oracles import ORACLES_BIEN_ETRE

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cartes.db'

EN_LIGNE = bool(os.environ.get("RENDER"))   # Render ajoute tout seul cette variable

# ⚠️ Clé secrète indispensable pour Flask (elle protège la connexion « gestion »).
# En ligne : variable SECRET_KEY sur Render. Sans elle, une clé au hasard (il faudra
# retaper le code après chaque mise à jour du site).
app.secret_key = os.environ.get("SECRET_KEY") or (secrets.token_hex(32) if EN_LIGNE else "isa-zen-sur-l-ordinateur")
app.permanent_session_lifetime = timedelta(days=365)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = EN_LIGNE

# Le code secret pour ajouter / ranger les vidéos (pas pour regarder : le site reste ouvert).
# En ligne : variable MOT_DE_PASSE sur Render. Sur l'ordinateur, le code est « laure ».
MOT_DE_PASSE = os.environ.get("MOT_DE_PASSE") or ("" if EN_LIGNE else "laure")

db = SQLAlchemy(app)

class Carte(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)

with app.app_context():
    db.create_all()

# Les vidéos : dans la base (remplie avec data.py la toute première fois)
base.initialiser(VIDEOS_DATA)

def get_horoscope_api():
    try:
        url = "https://horoscope-app-api.vercel.app/api/v1/get-horoscope/daily?sign=aries&day=today"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            texte_anglais = response.json()['data']['horoscope']
            try:
                return GoogleTranslator(source='en', target='fr').translate(texte_anglais)
            except Exception:
                # Texte de secours élégant en français si la traduction bloque
                return "Une énergie sereine et lumineuse vous accompagne aujourd'hui, prenez le temps d'accueillir l'instant présent."
        return "Le ciel est calme, profitez de l'instant."
    except Exception as e:
        return "Une énergie sereine vous accompagne aujourd'hui, prenez le temps de respirer."

@app.route('/apple-touch-icon.png')
@app.route('/apple-touch-icon-precomposed.png')
def icone_iphone():
    # L'iPhone cherche aussi son icône à la racine du site
    return app.send_static_file('Images/apple-touch-icon.png')

@app.route('/')
def home():
    now = datetime.now()
    jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    date_fr = f"{jours[now.weekday()]} {now.day} {mois[now.month-1]} {now.year}"
    heure_fr = now.strftime("%H:%M")

    today_ordinal = date.today().toordinal()
    random.seed(today_ordinal)
    
    carte_du_jour = random.choice(ORACLES_BIEN_ETRE)
    
    random.seed()

    horoscope_du_jour = get_horoscope_api()

    return render_template('index.html', 
                           carte=carte_du_jour, 
                           horoscope=horoscope_du_jour, 
                           date=date_fr, 
                           heure=heure_fr,
                           personnes=base.tout(),
                           gestion=bool(session.get("gestion")),
                           alertes=_alertes() if session.get("gestion") else [])


# ---------- Gestion : le code secret ----------

def _alertes():
    """Ce qui manque sur Render pour que la gestion marche bien."""
    a = []
    if EN_LIGNE and not base.DATABASE_URL:
        a.append("Il manque DATABASE_URL sur Render : les vidéos ajoutées seront effacées "
                 "à la prochaine mise à jour du site.")
    if EN_LIGNE and not os.environ.get("SECRET_KEY"):
        a.append("Il manque SECRET_KEY sur Render : il faudra retaper le code après chaque mise à jour.")
    return a


@app.route("/gestion", methods=["GET", "POST"])
def gestion():
    erreur = ""
    if not MOT_DE_PASSE:
        erreur = "La gestion n'est pas encore activée : ajoute la variable MOT_DE_PASSE sur Render."
    elif request.method == "POST":
        if secrets.compare_digest(request.form.get("code", "").strip().lower(), MOT_DE_PASSE.strip().lower()):
            session.permanent = True
            session["gestion"] = True
            return redirect(url_for("home"))
        erreur = "Ce n'est pas le bon code."
    return render_template("gestion.html", erreur=erreur, actif=bool(MOT_DE_PASSE))


@app.route("/gestion/sortir")
def sortir():
    session.pop("gestion", None)
    return redirect(url_for("home"))


@app.before_request
def verifier_gestion():
    # Tout ce qui modifie les vidéos (/api/...) demande d'être entrée avec le code
    if request.path.startswith("/api/") and not session.get("gestion"):
        return jsonify(erreur="Il faut retaper le code de gestion (va sur /gestion)."), 401
    return None


def _erreur(message, code=400):
    return jsonify(erreur=message), code


@app.route("/api/tout")
def api_tout():
    return jsonify(personnes=base.tout())


# ---------- Ajouter : un lien de playlist, de vidéo ou de chaîne ----------

@app.route("/api/analyser", methods=["POST"])
def api_analyser():
    lien = (request.json or {}).get("lien", "").strip()
    if not lien:
        return _erreur("Colle d'abord un lien YouTube.")
    try:
        res = youtube.analyser(lien)
    except ErreurYouTube as e:
        return _erreur(str(e))
    chaine = res["chaine"]
    pid = base.trouver_personne(chaine.get("id", ""), chaine.get("url", ""), chaine.get("nom", ""))
    if not pid and res["sorte"] == "video" and chaine.get("url"):
        # Pour une vidéo seule, on va chercher l'identifiant de sa chaîne pour reconnaître le créateur
        try:
            ch = youtube.en_memoire(("chaine-info", chaine["url"]),
                                    lambda: youtube.lire_chaine(chaine["url"], 1, 1)["chaine"])
            chaine.update(id=ch.get("id", ""), avatar=ch.get("avatar", ""))
            pid = base.trouver_personne(chaine["id"], chaine["url"])
        except ErreurYouTube:
            pass
    deja = base.videos_de(pid) if pid else set()
    for v in res["videos"]:
        v["deja"] = v["id"] in deja
    res["personne_id"] = pid
    # Pour une chaîne : ses playlists, pour pouvoir en faire une catégorie chacune
    res["playlists"] = []
    if res["sorte"] == "chaine" and chaine.get("url"):
        try:
            res["playlists"] = youtube.en_memoire(("playlists", chaine["url"]),
                                                  lambda: youtube.lire_playlists_chaine(chaine["url"]))
        except ErreurYouTube:
            pass
    return jsonify(res)


@app.route("/api/ajouter-playlist", methods=["POST"])
def api_ajouter_playlist():
    """Une playlist d'une chaîne → une catégorie (la page les envoie une par une)."""
    d = request.json or {}
    playlist_id = youtube.id_playlist(d.get("playlist_id", ""))
    if not playlist_id:
        return _erreur("Playlist inconnue.")
    try:
        pl = youtube.lire_playlist(playlist_id)
    except ErreurYouTube as e:
        return _erreur(str(e))

    pid = d.get("personne_id")
    chaine = d.get("chaine") or {}
    if not pid:
        nom = (d.get("nouvelle_personne") or "").strip()
        if not nom:
            return _erreur("Choisis le créateur, ou écris le nom d'un nouveau.")
        pid = base.trouver_personne(nom=nom) or base.creer_personne(
            nom[:120], chaine.get("id", ""), chaine.get("url", ""), chaine.get("avatar", ""))
    else:
        pid = int(pid)
        if not base.personne(pid):
            return _erreur("Ce créateur n'existe plus.")
    base.completer_personne(pid, chaine.get("id", ""), chaine.get("url", ""), chaine.get("avatar", ""))

    # La catégorie qui suit déjà cette playlist (ou qui porte son nom), sinon une nouvelle
    titre = (d.get("titre") or pl["titre"] or "Playlist").strip()[:120]
    cats = base.personne(pid)["categories"]
    cat = next((c for c in cats if c["playlist_id"] == playlist_id), None) or \
        next((c for c in cats if c["nom"].strip().lower() == titre.lower()), None)
    suivre = bool(d.get("suivre"))
    if cat:
        cid = cat["id"]
        if suivre:
            base.suivre_playlist(cid, playlist_id)
    else:
        cid = base.creer_categorie(pid, titre, playlist_id, suivre)
    n = base.ajouter_videos(cid, pl["videos"])
    youtube._memoire.clear()
    return jsonify(ok=True, ajoutees=n, personne_id=pid, categorie_id=cid, total=len(pl["videos"]))


@app.route("/api/ajouter", methods=["POST"])
def api_ajouter():
    d = request.json or {}
    videos = [v for v in d.get("videos") or [] if youtube.id_video(v.get("id", ""))]
    if not videos:
        return _erreur("Aucune vidéo cochée.")

    pid = d.get("personne_id")
    chaine = d.get("chaine") or {}
    if not pid:
        nom = (d.get("nouvelle_personne") or "").strip()
        if not nom:
            return _erreur("Choisis le créateur, ou écris le nom d'un nouveau.")
        pid = base.trouver_personne(nom=nom) or base.creer_personne(
            nom[:120], chaine.get("id", ""), chaine.get("url", ""), chaine.get("avatar", ""))
    else:
        pid = int(pid)
        if not base.personne(pid):
            return _erreur("Ce créateur n'existe plus.")
    base.completer_personne(pid, chaine.get("id", ""), chaine.get("url", ""), chaine.get("avatar", ""))

    cid = d.get("categorie_id")
    playlist_id = d.get("playlist_id") or ""
    suivre = bool(d.get("suivre")) and bool(playlist_id)
    if not cid:
        nom_cat = (d.get("nouvelle_categorie") or "").strip()
        if not nom_cat:
            return _erreur("Choisis la catégorie, ou écris le nom d'une nouvelle.")
        cid = base.creer_categorie(pid, nom_cat[:120], playlist_id, suivre)
    else:
        cid = int(cid)
        if suivre:
            base.suivre_playlist(cid, playlist_id)
    n = base.ajouter_videos(cid, videos)
    youtube._memoire.clear()
    return jsonify(ok=True, ajoutees=n, personne_id=pid, categorie_id=cid)


# ---------- Les autres vidéos de chaque créateur ----------

@app.route("/api/autres/<int:pid>")
def api_autres(pid):
    p = base.personne(pid)
    if not p:
        return _erreur("Ce créateur n'existe plus.", 404)
    pages = max(1, min(int(request.args.get("pages", 1)), 20))
    forcer = request.args.get("forcer") == "1"
    probleme = ""

    # 1) Retrouver sa chaîne si on ne la connaît pas encore (grâce à une de ses vidéos)
    if not p["chaine_url"] and not p["chaine_id"]:
        deja = list(base.videos_de(pid))
        if deja:
            try:
                info = youtube.en_memoire(("video", deja[0]), lambda: youtube.lire_video(deja[0]))
                base.completer_personne(pid, chaine_url=info["chaine"]["url"])
                p = base.personne(pid)
            except ErreurYouTube:
                pass

    trouvees = {}   # id -> vidéo (l'ordre d'arrivée est gardé)
    fin = True

    # 2) Les vidéos des playlists suivies (avec la catégorie déjà choisie)
    for cat in p["categories"]:
        if cat["suivie"] and cat["playlist_id"]:
            try:
                pl = youtube.en_memoire(("pl", cat["playlist_id"]),
                                        lambda: youtube.lire_playlist(cat["playlist_id"], 300), forcer)
                for v in pl["videos"]:
                    trouvees.setdefault(v["id"], dict(v, categorie_id=cat["id"], source=cat["nom"]))
            except ErreurYouTube as e:
                probleme = str(e)

    # 3) Les vidéos de sa chaîne, des plus récentes aux plus anciennes
    url = p["chaine_url"] or (f"https://www.youtube.com/channel/{p['chaine_id']}" if p["chaine_id"] else "")
    if url:
        try:
            ch = youtube.en_memoire(("chaine", url, pages),
                                    lambda: youtube.lire_chaine(url, 1, 100 * pages), forcer)
            base.completer_personne(pid, ch["chaine"].get("id", ""), "", ch["chaine"].get("avatar", ""))
            if "/@" in ch["chaine"].get("url", ""):   # le lien en « @nom » est plus parlant
                base.lien_chaine_lisible(pid, ch["chaine"]["url"])
            fin = len(ch["videos"]) < 100 * pages
            for v in ch["videos"]:
                trouvees.setdefault(v["id"], dict(v, categorie_id=None, source="chaîne"))
        except ErreurYouTube as e:
            secours = youtube.flux_rss(p["chaine_id"])
            if secours:
                for v in secours:
                    trouvees.setdefault(v["id"], dict(v, categorie_id=None, source="chaîne"))
            else:
                probleme = str(e)

    deja = base.videos_de(pid)
    ignorees = base.ignorees_de(pid)
    autres = [v for v in trouvees.values() if v["id"] not in deja and v["id"] not in ignorees]
    return jsonify(videos=autres, fin=fin, chaine_connue=bool(url), probleme=probleme,
                   nb_ignorees=len(ignorees), personne=base.personne(pid))


@app.route("/api/ignorer", methods=["POST"])
def api_ignorer():
    d = request.json or {}
    base.ignorer(int(d["personne_id"]), [v for v in d.get("videos", []) if youtube.id_video(v)])
    return jsonify(ok=True)


@app.route("/api/ne-plus-ignorer", methods=["POST"])
def api_ne_plus_ignorer():
    base.ne_plus_ignorer(int((request.json or {})["personne_id"]))
    return jsonify(ok=True)


# ---------- Ranger ----------

@app.route("/api/personne/<int:pid>", methods=["POST"])
def api_personne(pid):
    d = request.json or {}
    action = d.get("action")
    if action == "renommer" and d.get("nom", "").strip():
        base.renommer_personne(pid, d["nom"].strip()[:120])
    elif action == "chaine":
        lien = youtube.lien_chaine(d.get("lien", ""))
        if not lien:
            vid = youtube.id_video(d.get("lien", ""))
            if not vid:
                return _erreur("Colle le lien de la chaîne (ou d'une de ses vidéos).")
            try:
                lien = youtube.lire_video(vid)["chaine"]["url"]
            except ErreurYouTube as e:
                return _erreur(str(e))
        try:
            ch = youtube.lire_chaine(lien, 1, 1)["chaine"]
        except ErreurYouTube as e:
            return _erreur(str(e))
        base.changer_chaine(pid, ch.get("id", ""), ch.get("url", lien), ch.get("avatar", ""))
        youtube._memoire.clear()
    elif action == "supprimer":
        base.supprimer_personne(pid)
    else:
        return _erreur("Je n'ai pas compris.")
    return jsonify(ok=True)


@app.route("/api/categorie/<int:cid>", methods=["POST"])
def api_categorie(cid):
    d = request.json or {}
    action = d.get("action")
    if action == "renommer" and d.get("nom", "").strip():
        base.renommer_categorie(cid, d["nom"].strip()[:120])
    elif action == "arreter":
        base.arreter_suivi(cid)
    elif action == "supprimer":
        base.supprimer_categorie(cid)
    else:
        return _erreur("Je n'ai pas compris.")
    return jsonify(ok=True)


@app.route("/api/retirer", methods=["POST"])
def api_retirer():
    """Retire une vidéo de tout le site."""
    vid = youtube.id_video((request.json or {}).get("id", ""))
    if not vid:
        return _erreur("Vidéo inconnue.")
    if not base.retirer_du_site(vid):
        return _erreur("Cette vidéo n'est déjà plus sur le site.")
    youtube._memoire.clear()
    return jsonify(ok=True)


@app.route("/api/video/<int:numero>", methods=["POST"])
def api_video(numero):
    d = request.json or {}
    if d.get("action") == "deplacer" and d.get("categorie_id"):
        base.deplacer_video(numero, int(d["categorie_id"]))
    elif d.get("action") == "supprimer":
        base.supprimer_video(numero)
    else:
        return _erreur("Je n'ai pas compris.")
    return jsonify(ok=True)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=True)
