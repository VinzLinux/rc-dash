"""RC Dash — tableau de bord Reality Cruise par-dessus Live for Speed.

Windows : fenêtre transparente toujours devant LFS (LFS en fenêtré ou plein écran fenêtré).
Linux   : fenêtre GTK transparente au-dessus de LFS (X11, GNOME, KDE Plasma, Hyprland/Sway).
          « rc-dash --basculer » (ou relancer RC Dash) = verrouiller / déverrouiller ;
          « rc-dash --apercu » = ancienne fenêtre d'aperçu tkinter (tests).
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


def dialogues(f):
    """Petites fenêtres : tkinter sous Windows (et aperçu), GTK pour la vraie fenêtre Linux."""
    if not WINDOWS and hasattr(f, "w"):
        from rcdash import fenetre_gtk
        return fenetre_gtk
    return outils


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

    lignes_ecran = []
    if not WINDOWS and hasattr(f, "w"):
        from rcdash import fenetre_gtk
        liste = fenetre_gtk.ecrans()
        if len(liste) > 1:
            actuel = next((i for i, e in enumerate(liste) if e == list(t.ecran)), 0)

            def ecran_suivant():
                t.R["ecran"] = liste[(actuel + 1) % len(liste)]
                t.changer_ecran(t.R["ecran"])
                R["position"] = None
                f.visible = False
                f.w.hide()
                t.sauver()
            lignes_ecran = [(tr("Écran du jeu : %d / %d (changer)") % (actuel + 1, len(liste)), ecran_suivant, False)]

    verrou = tr("Verrouiller (les clics passent au jeu)   Ctrl+Alt+D") if WINDOWS \
        else tr("Verrouiller (les clics passent au jeu)")
    return [
        (verrou, f.basculer_verrou, R["verrouille"]),
        (tr("Plus grand"), lambda: f.changer_echelle(1.1), False),
        (tr("Plus petit"), lambda: f.changer_echelle(1 / 1.1), False),
        (tr("Remettre en bas au centre"), recentrer, False),
        *lignes_ecran,
        None,
        (tr("Banque et objectif…"), lambda: f.dialogue(dialogues(f).saisir_argent), False),
        (tr("Configurer LFS (InSim + OutGauge)…"),
         lambda: f.dialogue(lambda: dialogues(f).configurer_lfs(t, f.message)), False),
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
    elif "--apercu" in sys.argv:
        from rcdash import fenetre_tk
        t = Tableau()
        fenetre_tk.lancer(t, actions)
    else:
        main_linux()


def main_linux():
    from rcdash import fenetre_gtk as fg
    from rcdash.app import VERSION
    if "--version" in sys.argv:
        print("RC Dash", VERSION)
        return
    if "--basculer" in sys.argv or "--quitter" in sys.argv:
        if not fg.envoyer_instance("quitter" if "--quitter" in sys.argv else "basculer"):
            langue.choisir(langue.langue_systeme())
            print(tr("RC Dash ne tourne pas (lancez-le d'abord : rc-dash &)."))
        return
    attente = []
    if not fg.serveur_instance(lambda ordre: attente and attente[0].ordre(ordre)):
        # déjà lancé : relancer RC Dash = verrouiller / déverrouiller
        fg.envoyer_instance("basculer")
        return
    mode = fg.preparer()
    from rcdash import capture_linux
    from rcdash.app import DONNEES
    import signal
    t = Tableau()
    print("RC Dash", VERSION, "· fenêtre :", mode, "· écran du jeu :", t.ecran, flush=True)
    capture_linux.preparer(DONNEES, t.ecran, t.ecran_du_partage)
    f = None
    f = fg.Fenetre(t, lambda: actions(t, f))
    attente.append(f)
    signal.signal(signal.SIGTERM, lambda *_: f.quitter())
    if t.R["verrouille"]:
        fg.notifier(tr("RC Dash est verrouillé : relancez-le (ou « rc-dash --basculer ») pour le déverrouiller."))
    f.boucle()
    t.sauver()


if __name__ == "__main__":
    main()
