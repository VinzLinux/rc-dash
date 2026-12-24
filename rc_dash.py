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


def aide_page(R):
    if WINDOWS:
        ici = tr("• Raccourci clavier : %s (changeable : « raccourci_page » dans reglages.json)\n"
                 "• Ou lancer « RC Dash.exe --page » (Stream Deck, logiciel du volant…)") % R.get("raccourci_page")
    else:
        ici = tr("• Commande : rc-dash --page — à mettre sur un raccourci clavier du bureau,\n"
                 "  une touche de Stream Deck, etc.\n• Ou un simple clic sur le dash quand il est déverrouillé")
    return tr("Changer de page (Cruise, Objectif, Sapin en décembre, Messages) :\n\n") + ici + tr(
        "\n• Dans LFS : taper  /o page  (peut aller sur une touche de message de LFS, ex. Ctrl+F12,\n"
        "  et donc sur un bouton du volant si LFS ou son logiciel le permet)")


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
    maj = [(tr("Mise à jour %s disponible : ouvrir la page") % t.maj, t.ouvrir_page_maj, False), None] if t.maj else []
    return [
        *maj,
        (verrou, f.basculer_verrou, R["verrouille"]),
        (tr("Plus grand"), lambda: f.changer_echelle(1.1), False),
        (tr("Plus petit"), lambda: f.changer_echelle(1 / 1.1), False),
        (tr("Remettre en bas au centre"), recentrer, False),
        None,
        (tr("Vitesse : km/h"), lambda: t.choisir_unite("kmh"), R.get("unite", "kmh") == "kmh"),
        (tr("Vitesse : mph (distances en miles)"), lambda: t.choisir_unite("mph"), R.get("unite") == "mph"),
        (tr("Vitesse : km/h + mph"), lambda: t.choisir_unite("les_deux"), R.get("unite") == "les_deux"),
        None,
        (tr("Page suivante"), t.page_suivante, False),
        (tr("Page : Objectif"), lambda: t.basculer_page("objectif"), "objectif" in (R.get("pages") or [])),
        (tr("Page : Sapin de Noël (décembre)"), lambda: t.basculer_page("sapin"), "sapin" in (R.get("pages") or [])),
        (tr("Page : Messages du serveur"), lambda: t.basculer_page("messages"), "messages" in (R.get("pages") or [])),
        (tr("Bouton « page suivante »…"), lambda: f.message(aide_page(R)), False),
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
        if "--page" in sys.argv:                 # bouton « page suivante » (raccourci, Stream Deck…)
            fw.envoyer_page()
            return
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
    if "--basculer" in sys.argv or "--quitter" in sys.argv or "--page" in sys.argv:
        ordre = "quitter" if "--quitter" in sys.argv else "page" if "--page" in sys.argv else "basculer"
        if not fg.envoyer_instance(ordre):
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
