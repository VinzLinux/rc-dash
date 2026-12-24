"""Langue de RC Dash : français ou anglais (23/12/2026).

Réglage "langue" de reglages.json : "auto" (langue de Windows : français → fr, sinon en), "fr" ou "en".
Les textes sont écrits en français dans le code ; tr() donne la version anglaise si besoin.
"""
import locale
import os
import sys

LANGUE = "fr"

EN = {
    # tableau de bord
    "ARGENT TOTAL": "TOTAL MONEY",
    "Banque": "Bank",
    "Sur moi": "Cash",
    "Objectif": "Goal",
    "ATTEINT !": "REACHED!",
    "reste": "left",
    "BONUS": "BONUS",
    "N": "L",                                   # niveau du bonus long (N5 → L5)
    "km/h": "km/h",
    "ODO": "ODO",
    "TRAJET": "TRIP",
    "EN LIGNE": "ONLINE",
    "CARBU": "FUEL",
    "Carbu": "Fuel",
    # écran de réglage
    "Glisser pour déplacer · molette = taille · clic droit = menu":
        "Drag to move · mouse wheel = size · right-click = menu",
    "Ctrl+Alt+D : verrouiller / déverrouiller": "Ctrl+Alt+D: lock / unlock",
    "LFS : en attente (tapez /insim %d dans LFS)": "LFS: waiting (type /insim %d in LFS)",
    "LFS : connecté": "LFS: connected",
    " · serveur : ": " · server: ",
    # menu
    "Verrouiller (les clics passent au jeu)   Ctrl+Alt+D": "Lock (clicks go to the game)   Ctrl+Alt+D",
    "Plus grand": "Bigger",
    "Plus petit": "Smaller",
    "Remettre en bas au centre": "Back to bottom centre",
    "Banque et objectif…": "Bank money and goal…",
    "Configurer LFS (InSim + OutGauge)…": "Set up LFS (InSim + OutGauge)…",
    "Phares auto la nuit (heure du jeu)": "Auto lights at night (in-game time)",
    "Phares coupés moteur arrêté": "Lights off when the engine stops",
    "Cacher au garage": "Hide in the garage",
    "Enregistrer les zones lues (dépannage)": "Save the screen areas read (troubleshooting)",
    "Quitter": "Quit",
    "Verrouiller (les clics passent au jeu)": "Lock (clicks go to the game)",
    "Écran du jeu : %d / %d (changer)": "Game screen: %d / %d (change)",
    # Linux
    "Relancer RC Dash : verrouiller / déverrouiller": "Launch RC Dash again: lock / unlock",
    "RC Dash tournait déjà : verrou basculé.": "RC Dash was already running: lock toggled.",
    "Verrouillé : les clics passent au jeu.": "Locked: clicks go to the game.",
    "Déverrouillé : glisser pour déplacer, molette = taille, clic droit = menu.":
        "Unlocked: drag to move, mouse wheel = size, right-click = menu.",
    "Annuler": "Cancel",
    # pages (v1.4)
    "OBJECTIF": "GOAL", "BANQUE": "BANK", "SUR MOI": "CASH", "RESTE": "LEFT",
    "Bonus standard : environ %d km · %s": "Standard bonus: about %d km · %s",
    "Bonus long : %d série(s) de 1000 km · %s": "Long bonus: %d run(s) of 1000 km · %s",
    "OBJECTIF ATTEINT !": "GOAL REACHED!",
    "SAPIN DU ": "XMAS TREE ", "BONUS REÇU !": "BONUS CLAIMED!", "KM FAITS : À RÉCLAMER !": "KM DONE: CLAIM IT!",
    "reste %d km · %s": "%d km left · %s", "Demain : %d km = %s": "Tomorrow: %d km = %s",
    "MESSAGES DU SERVEUR": "SERVER MESSAGES", "aucun message pour l'instant": "no messages yet",
    "Page suivante": "Next page",
    "Vitesse : km/h": "Speed: km/h",
    "Mise à jour %s disponible : clic droit sur le dash > Mise à jour": "Update %s available: right-click the dash > Update",
    "Mise à jour %s disponible : clic droit > Mise à jour": "Update %s available: right-click > Update",
    "Mise à jour %s disponible : ouvrir la page": "Update %s available: open the page",
    "Vitesse : mph (distances en miles)": "Speed: mph (distances in miles)",
    "Vitesse : km/h + mph": "Speed: km/h + mph",
    "Page : Objectif": "Page: Goal",
    "Page : Sapin de Noël (décembre)": "Page: Christmas tree (December)",
    "Page : Messages du serveur": "Page: Server messages",
    "Bouton « page suivante »…": "\"Next page\" button…",
    "• Raccourci clavier : %s (changeable : « raccourci_page » dans reglages.json)\n"
    "• Ou lancer « RC Dash.exe --page » (Stream Deck, logiciel du volant…)":
        "• Keyboard shortcut: %s (change it: \"raccourci_page\" in reglages.json)\n"
        "• Or run \"RC Dash.exe --page\" (Stream Deck, wheel software…)",
    "• Commande : rc-dash --page — à mettre sur un raccourci clavier du bureau,\n"
    "  une touche de Stream Deck, etc.\n• Ou un simple clic sur le dash quand il est déverrouillé":
        "• Command: rc-dash --page, bind it to a desktop keyboard shortcut,\n"
        "  a Stream Deck key, etc.\n• Or a simple click on the dash when it is unlocked",
    "Changer de page (Cruise, Objectif, Sapin en décembre, Messages) :\n\n":
        "Change page (Cruise, Goal, Christmas tree in December, Messages):\n\n",
    "\n• Dans LFS : taper  /o page  (peut aller sur une touche de message de LFS, ex. Ctrl+F12,\n"
    "  et donc sur un bouton du volant si LFS ou son logiciel le permet)":
        "\n• In LFS: type  /o page  (you can put it on an LFS message key, e.g. Ctrl+F12,\n"
        "  and so on a wheel button if LFS or your wheel software allows it)",
    "RC Dash ne tourne pas (lancez-le d'abord : rc-dash &).": "RC Dash is not running (start it first: rc-dash &).",
    "RC Dash est verrouillé : relancez-le (ou « rc-dash --basculer ») pour le déverrouiller.":
        "RC Dash is locked: launch it again (or \"rc-dash --basculer\") to unlock it.",
    # fenêtres et messages
    "RC Dash tourne déjà (Ctrl+Alt+D pour le déverrouiller).": "RC Dash is already running (Ctrl+Alt+D to unlock it).",
    "Argent en BANQUE sur RC (€) :": "Money in the BANK on RC (€):",
    "OBJECTIF à atteindre (€), 0 = aucun :": "GOAL to reach (€), 0 = none:",
    "Nom de l'objectif (ex. FZR) :": "Goal name (e.g. FZR):",
    "Dossier de Live for Speed (celui qui contient LFS.exe)": "Live for Speed folder (the one containing LFS.exe)",
    "LFS.exe n'est pas dans ce dossier.": "LFS.exe is not in this folder.",
    "InSim ouvert au démarrage de LFS (port %d)": "InSim opened when LFS starts (port %d)",
    "InSim : déjà réglé": "InSim: already set",
    "autoexec.lfs : ERREUR %s": "autoexec.lfs: ERROR %s",
    "cfg.txt PAS modifié : fermez LFS puis recommencez (LFS réécrit ce fichier en quittant)":
        "cfg.txt NOT changed: close LFS and try again (LFS rewrites this file when it quits)",
    "ATTENTION : OutGauge servait déjà (%s) ; ajoutez ce port dans « relais_outgauge » de reglages.json "
    "pour que l'autre programme le reçoive encore":
        "WARNING: OutGauge was already used (%s); add that port to \"relais_outgauge\" in reglages.json "
        "so the other program still gets it",
    "OutGauge envoyé à RC Dash (port %d) ; copie : cfg.txt.avant-rc-dash":
        "OutGauge sent to RC Dash (port %d); backup: cfg.txt.avant-rc-dash",
    "cfg.txt : ERREUR %s": "cfg.txt: ERROR %s",
    "OutGauge servait déjà au port %d : RC Dash le lui renvoie, l'autre programme continue de marcher":
        "OutGauge was already used on port %d: RC Dash forwards it there, the other program keeps working",
    "OutGauge pris par un autre programme (port %d) : clic droit > Configurer LFS":
        "OutGauge used by another program (port %d): right-click > Set up LFS",
    "OutGauge : rien reçu de LFS : clic droit > Configurer LFS": "OutGauge: nothing from LFS: right-click > Set up LFS",
}


def tr(texte):
    return EN.get(texte, texte) if LANGUE == "en" else texte


def langue_systeme():
    if sys.platform == "win32":
        try:
            import ctypes
            return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C else "en"
        except Exception:
            return "en"
    for v in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(v):
            return "fr" if os.environ[v].lower().startswith("fr") else "en"
    return "fr" if (locale.getlocale()[0] or "").lower().startswith("fr") else "en"


def choisir(reglage):
    global LANGUE
    LANGUE = reglage if reglage in ("fr", "en") else langue_systeme()
    return LANGUE
