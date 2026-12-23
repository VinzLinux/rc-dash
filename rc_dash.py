"""RC Dash — tableau de bord Reality Cruise par-dessus Live for Speed.

Windows : fenêtre transparente toujours devant LFS (LFS en fenêtré ou plein écran fenêtré).
Linux   : aperçu dans une fenêtre normale (tests).
"""
import os
import sys

if sys.platform == "win32" and getattr(sys, "frozen", False):
    # programme sans console : les print() vont dans un fichier
    _journal = os.path.join(os.environ.get("APPDATA", "."), "RC-Dash")
    os.makedirs(_journal, exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(_journal, "journal.txt"), "w", encoding="utf-8", buffering=1)

from rcdash.app import Tableau, WINDOWS  # noqa: E402
from rcdash import outils  # noqa: E402
from rcdash import langue  # noqa: E402
from rcdash.langue import tr  # noqa: E402


def actions(t, f):
    R = t.R

    def basculer(cle):
        def fn():
            R[cle] = not R[cle]
            t.sauver()
        return fn

    def recentrer():
        R["position"] = None
        f.visible = False
        t.sauver()

    def langue_choisie(code):
        def fn():
            R["langue"] = code
            langue.choisir(code)
            t.sauver()
        return fn

    return [
        (tr("Verrouiller (les clics passent au jeu)   Ctrl+Alt+D"), f.basculer_verrou, R["verrouille"]),
        (tr("Plus grand"), lambda: f.changer_echelle(1.1), False),
        (tr("Plus petit"), lambda: f.changer_echelle(1 / 1.1), False),
        (tr("Remettre en bas au centre"), recentrer, False),
        None,
        (tr("Banque et objectif…"), lambda: f.dialogue(outils.saisir_argent), False),
        (tr("Configurer LFS (InSim + OutGauge)…"), lambda: f.dialogue(lambda: outils.configurer_lfs(t, f.message)), False),
        None,
        (tr("Phares auto la nuit (heure du jeu)"), basculer("phares_auto"), R["phares_auto"]),
        (tr("Phares coupés moteur arrêté"), basculer("phares_contact"), R["phares_contact"]),
        (tr("Cacher au garage"), basculer("masquer_garage"), R["masquer_garage"]),
        (tr("Enregistrer les zones lues (dépannage)"), lambda: outils.enregistrer_zones(t), False),
        None,
        ("Français", langue_choisie("fr"), langue.LANGUE == "fr"),
        ("English", langue_choisie("en"), langue.LANGUE == "en"),
        None,
        (t.etat_insim + (tr(" · serveur : ") + t.cruise.serveur if t.cruise.serveur else ""), None, False),
        (tr("Quitter"), f.quitter, False),
    ]


def main():
    if WINDOWS:
        from rcdash import fenetre_win as fw
        fw.dpi_reel()
        if fw.deja_lance():
            langue.choisir(langue.langue_systeme())
            fw.message(tr("RC Dash tourne déjà (Ctrl+Alt+D pour le déverrouiller)."))
            return
        t = Tableau()
        f = None
        f = fw.Fenetre(t, lambda: actions(t, f))
        f.dialogue = fw.dialogue
        f.message = fw.message
        f.boucle()
        t.sauver()
    else:
        from rcdash import fenetre_tk
        t = Tableau()
        fenetre_tk.lancer(t, actions)


if __name__ == "__main__":
    main()
