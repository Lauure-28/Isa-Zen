"""Horoscope du jour, écrit en français, pour les 12 signes.

Il change chaque jour (et il est différent pour chaque signe), sans dépendre
d'un service extérieur : le même jour donne toujours le même texte.
"""
import random
from datetime import date

SIGNES = [
    ("belier", "Bélier", "♈", "21 mars – 19 avril", "feu"),
    ("taureau", "Taureau", "♉", "20 avril – 20 mai", "terre"),
    ("gemeaux", "Gémeaux", "♊", "21 mai – 20 juin", "air"),
    ("cancer", "Cancer", "♋", "21 juin – 22 juillet", "eau"),
    ("lion", "Lion", "♌", "23 juillet – 22 août", "feu"),
    ("vierge", "Vierge", "♍", "23 août – 22 septembre", "terre"),
    ("balance", "Balance", "♎", "23 septembre – 22 octobre", "air"),
    ("scorpion", "Scorpion", "♏", "23 octobre – 21 novembre", "eau"),
    ("sagittaire", "Sagittaire", "♐", "22 novembre – 21 décembre", "feu"),
    ("capricorne", "Capricorne", "♑", "22 décembre – 19 janvier", "terre"),
    ("verseau", "Verseau", "♒", "20 janvier – 18 février", "air"),
    ("poissons", "Poissons", "♓", "19 février – 20 mars", "eau"),
]

AMBIANCES = {
    "feu": [
        "Votre élan naturel est porté par une belle énergie aujourd'hui.",
        "Une étincelle d'enthousiasme vous donne envie d'avancer.",
        "Vous rayonnez d'une chaleur qui attire les autres vers vous.",
        "Votre courage est votre meilleur allié en ce jour.",
        "Une flamme intérieure vous pousse à oser un peu plus.",
    ],
    "terre": [
        "Vous avancez pas à pas, avec une stabilité rassurante.",
        "Le concret vous réussit : ce que vous construisez aujourd'hui tiendra.",
        "Votre patience est récompensée par un sentiment de paix.",
        "Vous avez besoin d'ancrage : la nature vous fera du bien.",
        "Une douce sérénité s'installe dans votre quotidien.",
    ],
    "air": [
        "Les idées circulent vite et votre esprit est en éveil.",
        "Une conversation pourrait vous ouvrir de nouvelles perspectives.",
        "Vous avez soif de légèreté et de nouveauté.",
        "Votre curiosité vous mène vers une belle découverte.",
        "Un vent de renouveau souffle sur vos pensées.",
    ],
    "eau": [
        "Votre intuition est particulièrement juste aujourd'hui.",
        "Vos émotions sont riches : accueillez-les avec douceur.",
        "Une sensibilité accrue vous rend attentive aux petits signes.",
        "Vous ressentez le besoin de vous ressourcer dans le calme.",
        "Votre cœur vous guide mieux que n'importe quel raisonnement.",
    ],
}

COMMUNS = [
    "La Lune vous invite à ralentir pour mieux écouter vos besoins.",
    "Les astres favorisent les nouveaux départs, même modestes.",
    "Une énergie de gratitude vous entoure et adoucit la journée.",
    "Le ciel éclaire ce qui était encore flou ces derniers temps.",
    "Une belle synchronicité pourrait se présenter à vous.",
    "C'est une journée propice à l'introspection et au recentrage.",
    "Vous sentez que quelque chose se libère en vous.",
    "Les planètes soutiennent vos projets de cœur.",
]

AMOUR = [
    "En amour, un geste tendre vaudra mieux que de longs discours.",
    "Côté cœur, osez dire ce que vous ressentez vraiment.",
    "Un proche a besoin de votre écoute : votre présence sera précieuse.",
    "Les liens familiaux sont mis en lumière, profitez de ces moments.",
    "Un message ou un appel inattendu pourrait vous réchauffer le cœur.",
    "Accordez-vous la même bienveillance que vous offrez aux autres.",
    "Une complicité se renforce grâce à un moment partagé simplement.",
    "En amitié, une belle surprise pourrait vous attendre.",
    "Laissez de côté les petites tensions : l'harmonie revient vite.",
    "Votre douceur touche ceux qui vous entourent plus que vous ne le pensez.",
]

QUOTIDIEN = [
    "Dans vos activités, une tâche que vous repoussiez se règle facilement.",
    "Un petit rangement ou un tri vous apportera une vraie légèreté.",
    "Faites une chose à la fois : vous serez plus efficace et plus sereine.",
    "Une bonne nouvelle d'ordre pratique pourrait arriver.",
    "Prenez le temps de planifier : vos idées gagneront en clarté.",
    "Votre créativité est stimulée, laissez-la s'exprimer.",
    "Une décision longtemps mûrie devient évidente.",
    "On apprécie votre aide et vos conseils aujourd'hui.",
    "Ne vous dispersez pas : l'essentiel suffit pour aujourd'hui.",
    "Un projet personnel avance mieux que prévu.",
]

BIEN_ETRE = [
    "Pour votre bien-être, quelques respirations profondes feront des merveilles.",
    "Une marche au grand air vous ressourcera.",
    "Hydratez-vous bien et accordez-vous une vraie pause.",
    "Une méditation guidée vous aidera à retrouver votre centre.",
    "Couchez-vous un peu plus tôt : votre corps vous remerciera.",
    "Un moment de lecture ou de musique douce apaisera votre esprit.",
    "Étirez-vous en douceur, votre dos en a besoin.",
    "Une tisane chaude et un peu de silence : votre recette du jour.",
    "Écrire quelques lignes dans un carnet vous aidera à y voir clair.",
    "Offrez-vous un petit plaisir, sans culpabilité.",
]

CONSEILS = [
    "Lâchez prise sur ce que vous ne pouvez pas contrôler.",
    "Faites confiance au rythme de la vie.",
    "Souriez à vous-même dans le miroir ce matin.",
    "Dites oui à ce qui vous fait du bien, non à ce qui vous épuise.",
    "Remerciez trois choses de votre journée avant de vous endormir.",
    "Soyez douce avec vous-même.",
    "Ce qui doit venir à vous trouvera son chemin.",
    "Ralentir n'est pas reculer.",
    "Écoutez votre petite voix intérieure.",
    "Chaque petit pas compte.",
]

COULEURS = ["vert sauge", "bleu ciel", "rose poudré", "lavande", "doré", "blanc nacré",
            "turquoise", "corail", "vert émeraude", "beige sable", "violet", "orange doux"]
PIERRES = ["quartz rose", "améthyste", "citrine", "aventurine", "labradorite", "pierre de lune",
           "œil de tigre", "lapis-lazuli", "cornaline", "sélénite", "jade", "aigue-marine"]
ETOILES = ["★★★★★", "★★★★☆", "★★★★☆", "★★★☆☆"]


def du_jour(jour=None):
    """Les 12 horoscopes du jour, dans l'ordre des signes."""
    jour = jour or date.today()
    resultat = []
    for i, (cle, nom, symbole, dates, element) in enumerate(SIGNES):
        r = random.Random(f"{jour.isoformat()}-{cle}")
        resultat.append({
            "cle": cle,
            "nom": nom,
            "symbole": symbole,
            "dates": dates,
            "texte": " ".join([
                r.choice(AMBIANCES[element] + COMMUNS),
                r.choice(AMOUR),
                r.choice(QUOTIDIEN),
                r.choice(BIEN_ETRE),
            ]),
            "conseil": r.choice(CONSEILS),
            "couleur": r.choice(COULEURS),
            "pierre": r.choice(PIERRES),
            "chiffre": r.randint(1, 9),
            "energie": r.choice(ETOILES),
        })
    return resultat
