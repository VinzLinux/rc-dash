"""Petites fenêtres (tkinter) et réglage de LFS pour RC Dash."""
import json
import os
import re
import time

from . import cruise as moteur_cruise
from .langue import tr


def _tk():
    import tkinter as tk
    racine = tk.Tk()
    racine.withdraw()
    racine.attributes("-topmost", True)
    return racine


def saisir_argent():
    """Banque, objectif et nom de l'objectif (argent.json, comme le widget de Vinz)."""
    from tkinter import simpledialog
    dossier = moteur_cruise.DOSSIER_ARGENT
    chemin = os.path.join(dossier, "argent.json")
    try:
        a = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        a = {}
    racine = _tk()
    try:
        banque = simpledialog.askinteger("RC Dash", tr("Argent en BANQUE sur RC (€) :"), parent=racine,
                                         initialvalue=a.get("banque") or 0, minvalue=0)
        if banque is None:
            return
        objectif = simpledialog.askinteger("RC Dash", tr("OBJECTIF à atteindre (€), 0 = aucun :"), parent=racine,
                                           initialvalue=a.get("objectif") or 0, minvalue=0)
        if objectif is None:
            return
        nom = simpledialog.askstring("RC Dash", tr("Nom de l'objectif (ex. FZR) :"), parent=racine,
                                     initialvalue=a.get("nom") or "")
        a.update({"banque": banque, "objectif": objectif, "nom": nom or "",
                  "date_banque": time.strftime("%Y-%m-%dT%H:%M:%S")})
        os.makedirs(dossier, exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    finally:
        racine.destroy()


def _remplacer(lignes, cle, valeur):
    for i, l in enumerate(lignes):
        if l.split(" ")[:len(cle.split())] == cle.split():
            lignes[i] = f"{cle} {valeur}"
            return
    lignes.append(f"{cle} {valeur}")


def regler_lfs(dossier, port_insim, port_outgauge, lfs_lance, relais=None):
    """autoexec.lfs ouvre InSim au démarrage ; cfg.txt envoie OutGauge à RC Dash.
    relais : liste « relais_outgauge » des réglages ; si OutGauge servait déjà un autre programme
    (LFS Companion, SimHub…), son port y est ajouté : RC Dash lui renvoie les données (24/12).
    Renvoie un texte de compte rendu."""
    fait = []
    script = os.path.join(dossier, "data", "script", "autoexec.lfs")
    try:
        texte = open(script, encoding="latin-1").read() if os.path.exists(script) else ""
        if not re.search(r"^/insim\s+%d\b" % port_insim, texte, re.M):
            os.makedirs(os.path.dirname(script), exist_ok=True)
            with open(script, "a", encoding="latin-1") as f:
                f.write(("\n" if texte and not texte.endswith("\n") else "") + f"/insim {port_insim}\n")
            fait.append(tr("InSim ouvert au démarrage de LFS (port %d)") % port_insim)
        else:
            fait.append(tr("InSim : déjà réglé"))
    except OSError as e:
        fait.append(tr("autoexec.lfs : ERREUR %s") % e)
    cfg = os.path.join(dossier, "cfg.txt")
    if lfs_lance:
        fait.append(tr("cfg.txt PAS modifié : fermez LFS puis recommencez (LFS réécrit ce fichier en quittant)"))
    else:
        try:
            lignes = open(cfg, encoding="latin-1").read().splitlines()
            ancien = next((l for l in lignes if l.startswith("OutGauge Port")), None)
            mode = next((l for l in lignes if l.startswith("OutGauge Mode")), "")
            if ancien and not mode.endswith(" 0") and ancien.split()[-1] != str(port_outgauge):
                try:
                    vieux = int(ancien.split()[-1])
                except ValueError:
                    vieux = 0
                if relais is not None and vieux:
                    if vieux not in [int(x) for x in relais]:
                        relais.append(vieux)
                    fait.append(tr("OutGauge servait déjà au port %d : RC Dash le lui renvoie, "
                                   "l'autre programme continue de marcher") % vieux)
                else:
                    fait.append(tr("ATTENTION : OutGauge servait déjà (%s) ; ajoutez ce port dans « relais_outgauge » "
                                   "de reglages.json pour que l'autre programme le reçoive encore") % ancien)
            if not os.path.exists(cfg + ".avant-rc-dash"):     # copie de l'original, une seule fois
                open(cfg + ".avant-rc-dash", "w", encoding="latin-1").write("\n".join(lignes) + "\n")
            for cle, val in (("OutGauge Mode", 2), ("OutGauge Delay", 1), ("OutGauge IP", "127.0.0.1"),
                             ("OutGauge Port", port_outgauge), ("OutGauge ID", 0)):
                _remplacer(lignes, cle, val)
            open(cfg, "w", encoding="latin-1").write("\n".join(lignes) + "\n")
            fait.append(tr("OutGauge envoyé à RC Dash (port %d) ; copie : cfg.txt.avant-rc-dash") % port_outgauge)
        except OSError as e:
            fait.append(tr("cfg.txt : ERREUR %s") % e)
    return "\n".join(fait)


def lfs_lance():
    import subprocess
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq LFS.exe"], capture_output=True, text=True,
                           creationflags=0x08000000)
        return "LFS.exe" in r.stdout
    except OSError:
        return False


def configurer_lfs(tableau, message):
    from tkinter import filedialog
    racine = _tk()
    try:
        depart = "C:\\LFS" if os.path.isdir("C:\\LFS") else None
        dossier = filedialog.askdirectory(parent=racine, title=tr("Dossier de Live for Speed (celui qui contient LFS.exe)"),
                                          initialdir=depart)
    finally:
        racine.destroy()
    if not dossier:
        return
    if not os.path.exists(os.path.join(dossier, "LFS.exe")):
        message(tr("LFS.exe n'est pas dans ce dossier."))
        return
    r = regler_lfs(dossier, tableau.R["insim_port"], tableau.R["outgauge_port"], lfs_lance(),
                   tableau.R["relais_outgauge"])
    tableau.R["dossier_lfs"] = dossier
    tableau.sauver()
    message(r)


def enregistrer_zones(tableau):
    """Copie des zones lues à l'écran (pour vérifier qu'elles tombent sur la barre RC)."""
    dossier = os.path.join(moteur_cruise.DOSSIER_ARGENT, "zones")
    os.makedirs(dossier, exist_ok=True)
    for nom in ("barre", "lieu"):
        z = tableau.zone(nom)
        moteur_cruise.capture(*z).save(os.path.join(dossier, f"zone-{nom}.png"))
    with open(os.path.join(dossier, "zones.txt"), "w", encoding="utf-8") as f:
        f.write(f"écran {tableau.ecran}\nbarre {tableau.zone('barre')}\nlieu {tableau.zone('lieu')}\n")
    try:
        os.startfile(dossier)
    except (AttributeError, OSError):
        pass
    return dossier
