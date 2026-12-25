"""Écran « Cruise » pour le VoCore 4" (2026-12-15), utilisé par lfs-chrono.

Sur un serveur de cruise (ex. RC Cruise), le chrono prédictif n'a pas de sens :
lfs-chrono bascule sur cet écran dès que le nom du serveur (IS_ISM) contient
un des mots de « cruise_serveurs » (~/.config/lfs-chrono.json).

Pages (toucher l'écran pour passer de l'une à l'autre) :
  1. CRUISE : argent + objectif à gauche (le GPS a été retiré le 21/12, pas assez
     précis), grosse vitesse, rapport, carburant, odo, temps sur le serveur ;
  2. OBJECTIF : banque, argent sur soi, barre de progression, route restante ;
  3. SAPIN (décembre) : bonus de Noël, km du jour / (jour du mois × 10 km) ;
  4. MESSAGES : les derniers messages du serveur (IS_MSO système / InSim).
Argent (21/12) : ~/.local/share/vinz-cruise/argent.json = saisi dans le widget
vinz.cruise-argent (banque, objectif) ; poche.json = « Cash » lu à l'écran.
Voyants de la coque : clignotant gauche / droit (OutGauge ShowLights),
orange quelques secondes à l'arrivée d'un message du serveur.

Démo sans LFS : python3 vocore_cruise.py [sortie.png] [page]
"""
import io
import json
import math
import re
import subprocess
import threading
import time
from collections import deque

from PIL import Image, ImageDraw, ImageFont

try:
    from . import langue as _langue
    from .langue import tr
except ImportError:                     # utilisé seul (sans RC Dash) : toujours en français
    class _langue:
        LANGUE = "fr"

    def tr(t):
        return t


# --- OCR protégé (2026-12-15) -------------------------------------------------
# tesseract active lui-même les exceptions flottantes (feenableexcept) : sur
# certaines images il meurt en SIGFPE (dépassement flottant). On neutralise ces
# pièges (LD_PRELOAD sans-fpe.so) ; si un plantage survient quand même : pas de
# core dump, image fautive gardée dans ~/.cache/vocore-cruise, lecture vide.
import os
import sys

WINDOWS = sys.platform == "win32"
# exécutable tesseract : variable RCDASH_TESSERACT (version Windows : livré à côté du programme)
TESSERACT = os.environ.get("RCDASH_TESSERACT", "tesseract")
_ENV_OCR = None
if not WINDOWS:
    # Linux : tesseract active les pièges flottants et peut mourir en SIGFPE (15/12) ;
    # sans-fpe.so les neutralise s'il est présent
    _SANS_FPE = os.path.expanduser("~/.local/lib/sans-fpe.so")
    if os.path.exists(_SANS_FPE):
        _ENV_OCR = dict(os.environ, LD_PRELOAD=_SANS_FPE)


def _options_processus():
    if WINDOWS:
        return {"creationflags": 0x08000000}            # CREATE_NO_WINDOW : pas de console qui clignote
    import resource
    return {"preexec_fn": lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0))}


def capture(x, y, w, h):
    """Image PIL RGB d'une zone de l'écran (coordonnées du bureau)."""
    if WINDOWS:
        import mss
        if not hasattr(capture, "sct"):
            capture.sct = mss.mss()
        g = capture.sct.grab({"left": int(x), "top": int(y), "width": int(w), "height": int(h)})
        return Image.frombytes("RGB", g.size, g.bgra, "raw", "BGRX")
    from . import capture_linux          # X11, grim ou portail selon le bureau
    return capture_linux.capture(x, y, w, h)


def ocr_tesseract(nb, psm):
    """nb : image PIL noir sur blanc (avant agrandissement). Renvoie le texte ou ""."""
    if nb.histogram()[0] < 15:          # presque aucun pixel noir : pas de texte
        return ""
    from PIL import ImageOps
    grand = ImageOps.expand(nb.resize((nb.width * 3, nb.height * 3), Image.LANCZOS), 12, fill=255)
    tampon = io.BytesIO()
    grand.save(tampon, "PNG")
    r = subprocess.run([TESSERACT, "stdin", "stdout", "--psm", str(psm)],
                       input=tampon.getvalue(), capture_output=True, timeout=5,
                       env=_ENV_OCR, **_options_processus())
    if r.returncode != 0:
        return ""
    return r.stdout.decode(errors="replace")

NOIR, BLANC, GRIS, GRIS_FONCE = (0, 0, 0), (240, 240, 240), (130, 130, 140), (45, 45, 55)
VERT, JAUNE, ORANGE, ROUGE, BLEU = (0, 220, 90), (255, 200, 0), (255, 130, 0), (255, 45, 45), (60, 140, 255)
CYAN = (0, 200, 230)

PSEUDO = "\0"                     # RC Dash : nom du joueur local, donné par InSim (IS_NPL)

# heure du jeu sur RC (cycle jour/nuit LFS 0.8D, 22/12) : pas dans InSim, réglée par /time (admin).
# Mesurée sur le panneau de la piste : le temps du jeu va 24 fois plus vite (1 jour = 1 h réelle).
# Repère : 22/12/2026 00:33:56.273 (heure du PC) = 09:55:23 en jeu. Si le serveur redémarre
# ou change son réglage, refaire une mesure devant le panneau et recalculer HEURE_JEU_K.
HEURE_JEU_MUL = 24
HEURE_JEU_K = 73252.4     # = (secondes de jeu - epoch × MUL) modulo 86400


def heure_jeu():
    """heure du jeu en secondes depuis minuit"""
    return (time.time() * HEURE_JEU_MUL + HEURE_JEU_K) % 86400
DL_FULLBEAM, DL_SIGNAL_L, DL_SIGNAL_R = 2, 32, 64


DOSSIER_ARGENT = os.environ.get("RCDASH_DONNEES") or os.path.expanduser("~/.local/share/vinz-cruise")
# mesures de Vinz en Swift Sport (21/12) : 200 km en 54 min, un arrêt à 186 € compris
# KM_H = 200 / 54 * 60
# 22/12 : FZR sur KY1R (ovale de Kyoto, 2,98 km), tours de 39,1 à 39,9 s → moyenne 39,5 s
# (arrêts au stand pas comptés : à affiner après une série mesurée)
TOUR_KM = 2.98
TOUR_S = 39.5
MILE = 0.621371                # 1 km = 0,621371 mile
KM_H_PISTE = TOUR_KM / TOUR_S * 3600
# 22/12 : + 5 min d'arrêt au stand (demande de Vinz) par tranche de KM_ARRET km
ARRET_MIN = 5
KM_ARRET = 1000
KM_H = KM_ARRET / (KM_ARRET / KM_H_PISTE + ARRET_MIN / 60)
ARRET_KM = 186 / 200
NET_STANDARD_KM = 1150 / 50 - ARRET_KM          # bonus standard : 1 150 € / 50 km
NET_SERIE = 51800 - 1000 * ARRET_KM             # bonus long : série complète de 1000 km


def euros(v):
    if v is None:
        return "--"
    return f"{v:,.0f} €" if _langue.LANGUE == "en" else f"{v:,.0f} €".replace(",", " ")


def duree(h):
    m = round(h * 60)
    return f"{m // 60} h {m % 60:02d}"


def _lire_json(nom):
    try:
        with open(os.path.join(DOSSIER_ARGENT, nom)) as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def sans_codes(texte):
    """Retire les codes couleur / page de code LFS (^1, ^L, ^v…)."""
    return re.sub(r"\^.", "", texte).strip()


# API publique de rcruise.net (v1.5) : argent, distance, bonus et rue du joueur, sans lecture d'écran.
# Rythme accordé par l'admin de Reality Cruise : une demande toutes les 10 s.
API_URL = "https://rcruise.net/api/user-lookup.php?username="
API_PERIODE = 10


class Cruise:
    def __init__(self, police, police_chiffres, mots=("cruise",), portee_m=120,
                 barre_zone=(2160, 0, 1440, 24), gps_zone=None, lieu_zone=(1920, 555, 280, 65)):
        self.f_vitesse = ImageFont.truetype(police_chiffres, 140)
        self.f_rapport = ImageFont.truetype(police_chiffres, 64)
        self.f_moyen = ImageFont.truetype(police_chiffres, 34)
        self.f_petit = ImageFont.truetype(police, 26)
        self.f_mini = ImageFont.truetype(police, 21)
        self.f_msg = ImageFont.truetype(police, 24)
        self.mots = [m.lower() for m in mots]
        self.portee = portee_m
        self.serveur = None
        self.messages = deque(maxlen=12)       # (heure locale "HH:MM", texte)
        # barre du serveur en haut de l'écran (boutons InSim du serveur, invisibles
        # pour l'InSim local) : lue par OCR (grim + tesseract) — 2026-12-15
        self.barre_zone = barre_zone
        self.lieu_zone = lieu_zone
        self.barre = {}                         # "cash", "odo", "distance" -> (valeur, heure)
        self.vu_dessin = 0.0
        self.argent_lu = (0.0, {}, {})          # (heure, argent.json, poche.json)
        self.poche_ecrite = None
        # sapin de Noël (21/12) : km du jour = « Distance » de la barre - valeur au début du jour
        self.sapin = _lire_json("sapin.json")   # date, depart, dernier, reclame
        self.sapin_ecrit = self.sapin.get("dernier", 0)
        # GPS du serveur : zone de l'écran (x, y, l, h Hyprland) recopiée ~5 fois/s
        self.gps = {}                           # dest, dist, fleche, limite, lieu -> (valeur, heure)
        threading.Thread(target=self._lire_gps, daemon=True).start()
        self.compte = None                      # nom d'utilisateur LFS du joueur (IS_NCN), pour l'API
        self.api_active = True
        self.api_vu = 0.0                       # dernière réponse correcte de l'API
        self.reset()
        threading.Thread(target=self._lire_barre, daemon=True).start()
        threading.Thread(target=self._lire_api, daemon=True).start()

    # ---------- données ----------

    def reset(self):
        """Nouveau serveur ou déconnexion."""
        self.voitures = {}                      # PLID -> (x, y, cap rad, vitesse km/h, heure)
        self.distance_m = 0.0
        self.dernier_point = None
        self.arrivee = time.monotonic()
        self.dernier_msg = 0.0
        self.og = None                          # (heure, rapport, tr/min, carbu 0..1, lumières)

    def sur_ism(self, p):
        nom = sans_codes(p[8:40].split(b"\0")[0].decode("latin-1"))
        if nom != self.serveur:
            self.serveur = nom
            self.reset()
            print("serveur :", nom, "(cruise)" if self.actif() else "", flush=True)

    def sur_mpe(self):
        if self.serveur:
            print("fin du multijoueur", flush=True)
        self.serveur = None
        self.reset()

    def actif(self):
        return bool(self.serveur) and any(m in self.serveur.lower() for m in self.mots)

    def sur_mso(self, p):
        """Messages : 0 = système (serveur / InSim du serveur), 3 = /o. Le chat des joueurs (1, 2) est ignoré."""
        if not self.actif() or p[6] not in (0, 3):
            return
        texte = sans_codes(p[8:].split(b"\0")[0].decode("latin-1"))
        if texte:
            self.messages.append((time.strftime("%H:%M"), texte))
            self.dernier_msg = time.monotonic()
            self._banque_message(texte)
            self._sapin_message(texte)
            # journal : pour trouver comment le serveur annonce banque et bonus (21/12)
            try:
                os.makedirs(DOSSIER_ARGENT, exist_ok=True)
                with open(os.path.join(DOSSIER_ARGENT, "messages.log"), "a") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texte + "\n")
            except OSError:
                pass

    def sur_voiture(self, plid, x, y, cap, vitesse, suivi, local=True):
        maintenant = time.monotonic()
        self.voitures[plid] = (x, y, cap, vitesse, maintenant)
        if plid != suivi:
            return
        if not local:
            # on regarde un autre joueur : ses km ne comptent pas (2026-12-15)
            self.dernier_point = None
            return
        # trajet = vitesse × temps entre deux mesures rapprochées (≤ 0,3 s) :
        # une téléportation, un retour au garage ou un trou ne peut rien ajouter
        # (l'ancienne somme des déplacements comptait 38 km pour 3 km réels, 15/12)
        if self.dernier_point and self.dernier_point[0] == plid:
            dt = maintenant - self.dernier_point[1]
            if 0 < dt <= 0.3:
                self.distance_m += vitesse / 3.6 * dt
        self.dernier_point = (plid, maintenant)

    def argent(self):
        """Banque, poche, total et objectif (fichiers relus au plus 1 fois/s)."""
        t = time.monotonic()
        if t - self.argent_lu[0] > 1:
            self.argent_lu = (t, _lire_json("argent.json"), _lire_json("poche.json"))
        _, a, p = self.argent_lu
        # argent sur soi : la valeur la plus récente (lue à l'écran ou saisie à la main)
        poche = p.get("poche")
        if poche is None or (a.get("date_poche") or "") > (p.get("date") or ""):
            poche = a.get("poche", poche)
        banque, objectif = a.get("banque") or 0, a.get("objectif") or 0
        total = banque + (poche or 0)
        return {"banque": banque, "poche": poche, "total": total, "objectif": objectif,
                "nom": a.get("nom") or "", "reste": max(0, objectif - total),
                "part": max(0.0, min(1.0, total / objectif)) if objectif else 0.0}

    @staticmethod
    def mouvement_banque(texte):
        """Variation de la banque annoncée par le serveur, ou 0. Textes vus le 21/12 :
        « You've successfully deposited 15,000 € to your bank account »
        « Bank interest of 181 € added to your bank account! »
        Retrait : texte pas encore vu, on suppose « You've … withdrawn/withdrew … your bank account »."""
        for motif, signe in ((r"You.{0,3}ve (?:successfully )?deposited ([\d.,]+).*your bank account", 1),
                             (r"Bank interest of ([\d.,]+).*added to your bank account", 1),
                             (r"You.{0,3}(?:ve)? ?(?:successfully )?withdr[ae]wn? ([\d.,]+).*your bank account", -1)):
            m = re.search(motif, texte, re.I)
            if m:
                chiffres = re.sub(r"\D", "", re.sub(r"[.,]\d{1,2}$", "", m.group(1).rstrip(".,")))
                return signe * int(chiffres or 0)
        return 0

    def _banque_message(self, texte):
        delta = self.mouvement_banque(texte)
        if not delta:
            return
        a = _lire_json("argent.json")
        if a.get("banque") is None:
            return
        a["banque"] = max(0, a["banque"] + delta)
        a["date_banque"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            # écrit sur place (pas de remplacement) : le widget surveille ce fichier
            with open(os.path.join(DOSSIER_ARGENT, "argent.json"), "w") as f:
                f.write(json.dumps(a, ensure_ascii=False) + "\n")
            self.argent_lu = (0.0, {}, {})
            print(f"banque : {delta:+d} → {a['banque']}", flush=True)
        except OSError as e:
            print("banque cruise :", e, flush=True)

    def _ecrire_poche(self, val):
        """Garde le « Cash » lu à l'écran pour le widget (seulement s'il change)."""
        if val == self.poche_ecrite:
            return
        try:
            os.makedirs(DOSSIER_ARGENT, exist_ok=True)
            tmp = os.path.join(DOSSIER_ARGENT, ".poche.tmp")
            with open(tmp, "w") as f:
                json.dump({"poche": val, "date": time.strftime("%Y-%m-%dT%H:%M:%S")}, f)
            os.replace(tmp, os.path.join(DOSSIER_ARGENT, "poche.json"))
            self.poche_ecrite = val
        except OSError as e:
            print("poche cruise :", e, flush=True)

    # ---------- API rcruise.net (v1.5) ----------

    def api_ok(self):
        return time.monotonic() - self.api_vu < 3 * API_PERIODE

    def _lire_api(self):
        """Toutes les 10 s sur le serveur : banque, poche, distance, bonus et rue depuis l'API
        publique du serveur. La lecture d'écran reste en secours (et pour la limitation et l'ODO)."""
        import urllib.parse
        import urllib.request
        erreur_dite = False
        while True:
            time.sleep(API_PERIODE)
            if not (self.api_active and self.compte and self.actif()):
                continue
            try:
                req = urllib.request.Request(API_URL + urllib.parse.quote(self.compte),
                                             headers={"User-Agent": "RC-Dash"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    u = json.load(r)["user"]
            except Exception as e:
                if not erreur_dite:
                    print("API rcruise.net :", e, flush=True)
                erreur_dite = True
                continue
            erreur_dite = False
            if not isinstance(u, dict) or not u.get("online"):
                continue
            maintenant = time.monotonic()
            if not self.api_ok():
                print("API rcruise.net : OK (" + self.compte + ")", flush=True)
            self.api_vu = maintenant
            comptes = {c.get("name"): c.get("balance") for c in u.get("bank_accounts") or []
                       if isinstance(c, dict)}
            if isinstance(comptes.get("Wallet"), (int, float)):
                val = int(comptes["Wallet"])
                self.barre["cash"] = (val, maintenant)
                self._ecrire_poche(val)
            if isinstance(comptes.get("Regular Savings Account"), (int, float)):
                self._banque_api(int(comptes["Regular Savings Account"]))
            dist = (u.get("statistics") or {}).get("totaldistance")
            if isinstance(dist, (int, float)) and dist > 0:
                val = round(dist / 1000, 1)
                self.barre["distance"] = (val, maintenant)
                self._suivre_sapin(val)
            od = u.get("online_data") or {}
            bonus = self._bonus("Bonus: " + sans_codes(str(od.get("bonus") or "")))
            if bonus:
                _, pct, km, niveau = bonus
                self.barre["bonus"] = (("L" if niveau else "S", pct, km, niveau), maintenant)
            rue = str(od.get("street") or "").strip()
            if rue:
                # nom exact : sert de référence à la lecture d'écran (plus réactive, donc prioritaire)
                vus = self.__dict__.setdefault("lieux_vus", {})
                vus[rue] = max(vus.get(rue, 0), 5) + 5
                self.api_rue = (rue, maintenant)

    def _banque_api(self, val):
        a = _lire_json("argent.json")
        if a.get("banque") == val:
            return
        a["banque"] = val
        a["date_banque"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            os.makedirs(DOSSIER_ARGENT, exist_ok=True)
            with open(os.path.join(DOSSIER_ARGENT, "argent.json"), "w") as f:
                f.write(json.dumps(a, ensure_ascii=False) + "\n")
            self.argent_lu = (0.0, {}, {})
        except OSError as e:
            print("banque cruise :", e, flush=True)

    # ---------- LFS en fenêtre : retrouver la barre et le cadre « Location » dans l'image (v1.4.1) ----------

    def localiser(self):
        """Cherche la barre du serveur (« Cash: » en rouge) sur tout l'écran du jeu, et en déduit
        la zone de la barre et celle du cadre « Location ». Marche LFS en plein écran ou en fenêtre.
        Renvoie True si la barre est trouvée (zones mises à jour)."""
        import numpy as np
        ex, ey, ew, eh = self.ecran_jeu
        a = np.asarray(capture(ex, ey, ew, eh).convert("RGB")).astype(np.int16)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        rouge = (r > 170) & (g < 90) & (b < 90)
        lignes = rouge.sum(axis=1)
        y, bandes = 0, []
        while y < len(lignes) and len(bandes) < 12:          # bandes de texte rouge, de haut en bas
            if lignes[y] >= 2:
                y0 = y
                while y < len(lignes) and lignes[y] >= 1:
                    y += 1
                xs = np.nonzero(rouge[y0:y].any(axis=0))[0]
                h = y - y0
                if 6 <= h <= 60 and xs[-1] - xs[0] > 25 * h:   # longue ligne de texte : candidate
                    bandes.append((y0, h, xs[0], xs[-1]))
            y += 1
        for y0, h, x0, x1 in bandes:
            k = h / 13                                          # 13 px de haut en 1080p
            zone = (ex + max(0, round(x0 - 40 * k)), ey + max(0, round(y0 - 5 * k)),
                    min(round(1300 * k), ew - max(0, round(x0 - 40 * k))), max(12, round(24 * k)))
            try:
                gris = np.asarray(capture(*zone)).max(axis=2)
                nb = Image.fromarray((255 - np.clip((gris.astype(int) - 140) * 255 // 115, 0, 255)).astype("uint8"))
                if not re.search(r"Cash", ocr_tesseract(nb, 7)):
                    continue
            except Exception:
                continue
            self.barre_zone = zone
            # cadre « Location » : bandeau gris clair au bord gauche de la fenêtre, ~523 px sous la barre
            haut, bas = y0 + round(420 * k), min(eh, y0 + round(600 * k))   # k approché : marge large
            gris_clair = ((abs(r - g) < 10) & (abs(g - b) < 10) & (r > 125) & (r < 180))[haut:bas]
            meilleur = None
            gauche = gris_clair[:, :max(1, int(x0))]           # le cadre est à gauche du texte de la barre
            for dy in range(gauche.shape[0]):
                xs = np.nonzero(gauche[dy])[0]
                if len(xs) < 150 * k:
                    continue
                coupures = np.nonzero(np.diff(xs) > 3)[0]
                debuts = np.concatenate(([0], coupures + 1))
                fins = np.concatenate((coupures, [len(xs) - 1]))
                for d, f in zip(debuts, fins):                  # morceau de la longueur du bandeau (~218 px)
                    long_ = xs[f] - xs[d]
                    # le plus long gagne : les lignes coupées par le mot « Location » sont plus courtes
                    if 140 * k <= long_ <= 300 * k and (not meilleur or long_ > meilleur[2] + 2):
                        meilleur = (haut + dy, xs[d], long_)
            if meilleur:
                ly, lx, _ = meilleur
                # 1re ligne trouvée = souvent sous le mot « Location » : remonter et descendre le bandeau
                while ly - 1 >= haut and gris_clair[ly - 1 - haut, lx + 3]:
                    ly -= 1
                bas_b = ly
                while bas_b + 1 < bas and gris_clair[bas_b + 1 - haut, lx + 3]:
                    bas_b += 1
                kk = (bas_b - ly + 1) / 19                      # bandeau : 19 px de haut en 1080p
                kk = kk if 0.4 * k < kk < 2.5 * k else k
                self.lieu_zone = (ex + max(0, round(lx - 20 * kk)), ey + bas_b + round(7 * kk),
                                  round(280 * kk), round(65 * kk))
            else:
                # pas de cadre visible : fenêtre 16:9 supposée, centrée sur la barre (texte centré)
                centre = x0 + 415 * k
                self.lieu_zone = (ex + max(0, round(centre - 960 * k)), ey + y0 + round(551 * k),
                                  round(280 * k), round(65 * k))
            print("zones trouvées : barre", self.barre_zone, "· lieu", self.lieu_zone,
                  "(cadre vu)" if meilleur else "(cadre supposé)", flush=True)
            return True
        return False

    def _lire_barre(self):
        """Toutes les 2 s, tant que l'écran Cruise est affiché : OCR de la barre
        « Cash: … - Distance: … km - Odo [VOITURE]: … km - Condition … ».
        Une valeur n'est retenue que si deux lectures de suite sont identiques."""
        import numpy as np
        from PIL import ImageOps
        precedent = {}
        ratees, derniere_recherche = 0, 0.0
        while True:
            time.sleep(2)
            if not self.actif() or time.monotonic() - self.vu_dessin > 3:
                precedent = {}
                continue
            # barre pas lue 3 fois de suite (LFS en fenêtre, déplacée…) : on la cherche à l'écran
            if (getattr(self, "zones_auto", False) and getattr(self, "ecran_jeu", None)
                    and ratees >= 3 and time.monotonic() - derniere_recherche > 10):
                derniere_recherche = time.monotonic()
                try:
                    if self.localiser():
                        ratees = 0
                except Exception as e:
                    print("recherche de la barre :", e, flush=True)
            try:
                a = np.asarray(capture(*self.barre_zone)).max(axis=2)
                # niveaux de gris gardés : en noir et blanc pur, les 9 étaient lus 8 (21/12)
                nb = Image.fromarray((255 - np.clip((a.astype(int) - 140) * 255 // 115, 0, 255)).astype("uint8"))
                texte = ocr_tesseract(nb, 7)
            except Exception as e:
                print("barre cruise :", e, flush=True)
                time.sleep(10)
                continue
            lu = {}
            m = re.search(r"Cash\W*([\d][\d.,]*)", texte)
            if m:
                lu["cash"] = int(re.sub(r"\D", "", m.group(1)))
            # distances : toujours 1 décimale → chiffres seuls / 10 (« , » et « . » se confondent)
            m = re.search(r"Distance\W*([\d][\d.,]*)\s*km", texte)
            if m:
                lu["distance"] = int(re.sub(r"\D", "", m.group(1))) / 10
            m = re.search(r"[O0D]do\b[^:]*:\W*([\d][\d.,]*)\s*km", texte)   # le « ] » est souvent mal lu
            if m:
                lu["odo"] = int(re.sub(r"\D", "", m.group(1))) / 10
                n = re.search(r"\[([^\]\)]*)[\]\)]\W*[\d]", texte)
                self.voiture_odo = n.group(1).strip() if n else None
            bonus = self._bonus(texte)
            if bonus:
                lu["bonus"] = bonus
            ratees = 0 if "cash" in lu else ratees + 1
            for cle, val in lu.items():
                if self.api_ok() and cle in ("cash", "distance", "bonus"):
                    continue          # l'API du serveur est plus sûre que la lecture d'écran
                if self._confirme(cle, precedent.get(cle), val):
                    self.barre[cle] = (val, time.monotonic())
                    if cle == "cash":
                        self._ecrire_poche(val)
                    elif cle == "distance":
                        self._suivre_sapin(val)
            precedent = lu

    @staticmethod
    def _ocr(img, seuil, psm):
        """OCR d'un texte blanc/gris clair : canaux tous > seuil et peu saturé
        (exclut le jaune des flèches et les reflets bleus de l'arceau)."""
        import numpy as np
        from PIL import ImageOps
        a = np.asarray(img).astype(int)
        mn = a.min(axis=2)
        texte = (mn > seuil) & (a.max(axis=2) - mn < 45)
        nb = Image.fromarray(np.where(texte, 0, 255).astype("uint8"))
        return ocr_tesseract(nb, psm).strip()

    @staticmethod
    def _ocr_rouge(img):
        import numpy as np
        a = np.asarray(img).astype(int)
        texte = (a[..., 0] > 210) & (a[..., 0] - np.maximum(a[..., 1], a[..., 2]) > 130)
        return ocr_tesseract(Image.fromarray(np.where(texte, 0, 255).astype("uint8")), 6).strip()

    @staticmethod
    def _confirme(cle, avant, val):
        """Deux lectures de suite d'accord. En roulant les km avancent entre deux
        lectures : on accepte jusqu'à 1 km de plus (l'argent, lui, doit être identique)."""
        if avant is None:
            return False
        if cle in ("distance", "odo"):
            return 0 <= val - avant <= 1
        if cle == "bonus":
            return (avant[0] == val[0] and avant[3] == val[3]
                    and 0 <= val[1] - avant[1] <= 3 and 0 <= val[2] - avant[2] <= 1)
        return avant == val

    # ---------- sapin de Noël ----------

    @staticmethod
    def pages():
        return ["cruise", "objectif"] + (["sapin"] if time.gmtime().tm_mon == 12 else []) + ["messages"]

    def _nouveau_jour(self):
        jour = time.strftime("%Y-%m-%d", time.gmtime())   # jour du SERVEUR (UTC, 22/12)
        if self.sapin.get("date") == jour:
            return False
        self.sapin = {"date": jour, "depart": self.sapin.get("dernier"),
                      "dernier": self.sapin.get("dernier"), "reclame": False}
        return True

    def _suivre_sapin(self, distance):
        change = self._nouveau_jour()
        s = self.sapin
        # départ inconnu : on part d'ici. Lecture incohérente (plus petite que le départ, ou + 1500 km) :
        # ignorée — une seule lecture ratée remettait le sapin à zéro (24/12 à 01:43) — sauf si elle
        # se répète 20 fois de suite (le compteur du serveur a vraiment changé).
        if s.get("depart") is None:
            s["depart"] = distance
            change = True
        elif not 0 <= distance - s["depart"] <= 1500 or distance < (s.get("dernier") or 0) - 1:
            self.sapin_bizarre = getattr(self, "sapin_bizarre", 0) + 1
            print("sapin : lecture incohérente ignorée", distance, "(départ", s["depart"], ")", flush=True)
            if self.sapin_bizarre < 20:
                return
            s["depart"] = distance
            change = True
        self.sapin_bizarre = 0
        s["dernier"] = distance
        if change or abs(distance - self.sapin_ecrit) >= 0.5:
            self._ecrire_sapin()

    def _ecrire_sapin(self):
        try:
            os.makedirs(DOSSIER_ARGENT, exist_ok=True)
            tmp = os.path.join(DOSSIER_ARGENT, ".sapin.tmp")
            with open(tmp, "w") as f:
                json.dump(self.sapin, f)
            os.replace(tmp, os.path.join(DOSSIER_ARGENT, "sapin.json"))
            self.sapin_ecrit = self.sapin.get("dernier") or 0
        except OSError as e:
            print("sapin cruise :", e, flush=True)

    def _sapin_message(self, texte):
        """« Pilote@Exemple claimed the Christmas tree bonus of 2,100 € for driving 210 km today! »"""
        t = texte.lower()
        if "claimed the christmas tree bonus" in t and PSEUDO and PSEUDO in t.split(" claimed ")[0].replace(" ", ""):
            self._nouveau_jour()
            self.sapin["reclame"] = True
            self._ecrire_sapin()
            print("sapin : bonus du jour réclamé", flush=True)

    @staticmethod
    def _bonus(texte):
        """« Bonus [S]: 48% (24.1 km) » → ("S", 48, 24.1). Le « % » est souvent lu
        « 7 » ou « / » : sans « % » ni « / », le dernier chiffre est donc le signe."""
        # 22/12 : le bonus long affiche un niveau « Bonus [L]: 8% (Lvl. 3 - 103.9 km) »
        m = re.search(r"Bonus\W*(\w)?[^:]{0,2}:\s*(\d{1,4})\s*([%/]?)[^(\d]*\(\s*"
                      r"(?:[Ll1I][a-z]{1,3}\W+([\dSsOoIl]{1,2})\W+)?([\d.,]+)\s*k", texte)
        if not m:
            return None
        pct = m.group(2) if m.group(3) else m.group(2)[:-1]
        km = re.sub(r"\D", "", m.group(5))
        if not pct or not km or int(pct) > 100:
            return None
        genre = {"5": "S", "s": "S", "l": "L", "I": "L", "1": "L"}.get(m.group(1), m.group(1) or "")
        # tesseract Windows lit parfois « Lvl. 5 » comme « Lyl. S » (23/12)
        niv = (m.group(4) or "").translate(str.maketrans("SsOoIl", "550011"))
        niveau = int(niv) if niv.isdigit() else None
        return genre, int(pct), int(km) / 10, niveau

    @staticmethod
    def _limite(texte):
        """« 0 kmh / 120 kmh » → 120 (le « / » est parfois lu « 7 » ou « /7 »)."""
        m = re.search(r"k\w*\s*[/7]*\s*(\d{2,3})\s*k", texte)
        lim = int(m.group(1)) if m else 0
        return lim if lim and lim % 5 == 0 else None

    def _lire_gps(self):
        """Chaque seconde : case « Location » (« 0 kmh / 40 kmh » + lieu) — 15/12.
        La ligne GPS (flèche, distance, destination) n'est plus lue depuis le 21/12."""
        prec = {}
        while True:
            time.sleep(1)
            if not self.actif() or time.monotonic() - self.vu_dessin > 3:
                continue
            try:
                ecran = capture(*self.lieu_zone)
                loc = self._ocr_rouge(ecran)          # texte rouge (vu le 21/12)…
                if not self._limite(loc):
                    loc = self._ocr(ecran, 200, 6)    # …ou blanc (vu le 15/12)
            except Exception as e:
                print("GPS cruise :", e, flush=True)
                time.sleep(5)
                continue
            maintenant = time.monotonic()
            lim = self._limite(loc)
            if lim:
                if prec.get("limite") == lim:
                    self.gps["limite"] = (lim, maintenant)
                prec["limite"] = lim
            lignes = [l.strip() for l in loc.splitlines() if l.strip()]
            if len(lignes) >= 2 and re.search(r"[A-Za-z]{3}", lignes[-1]):
                lieu = self._corriger_lieu(re.sub(r"^[^A-Za-z]+", "", lignes[-1]))
                if prec.get("lieu") == lieu:
                    self.gps["lieu"] = (lieu, maintenant)
                prec["lieu"] = lieu

    # lettres que la lecture d'écran confond (« Dval Ring » pour « Oval Ring », 24/12)
    CONFUSIONS = {"D": "O", "O": "D", "0": "O", "l": "I", "I": "l", "1": "l", "rn": "m", "m": "rn"}

    def _corriger_lieu(self, lieu):
        """Un lieu déjà vu souvent gagne contre une lecture qui n'en diffère que par une lettre confondue."""
        vus = self.__dict__.setdefault("lieux_vus", {})
        if lieu in vus and vus[lieu] >= 5:
            vus[lieu] += 1
            return lieu
        for faux, vrai in self.CONFUSIONS.items():
            debut = 0
            while (i := lieu.find(faux, debut)) >= 0:
                essai = lieu[:i] + vrai + lieu[i + len(faux):]
                if vus.get(essai, 0) > vus.get(lieu, 0) + 2:
                    vus[essai] += 1
                    return essai
                debut = i + 1
        # « Dval » : en début de mot, un D suivi d'une consonne (sauf r, h, w, y) est un O mal lu
        corrige = re.sub(r"\bD(?=[bcdfgjklmnpqstvxz])", "O", lieu)
        if corrige != lieu and not vus.get(lieu):
            lieu = corrige
        vus[lieu] = vus.get(lieu, 0) + 1
        return lieu

    def info_gps(self, cle, age=4):
        v = self.gps.get(cle)
        if v and time.monotonic() - v[1] < age:
            return v[0]
        if cle == "lieu":                  # lecture d'écran muette : la rue donnée par l'API
            v = getattr(self, "api_rue", None)
            if v and time.monotonic() - v[1] < 3 * API_PERIODE:
                return v[0]
        return None

    def valeur_barre(self, cle):
        v = self.barre.get(cle)
        return v[0] if v and time.monotonic() - v[1] < 30 else None

    def retirer(self, plid):
        self.voitures.pop(plid, None)

    def sur_outgauge(self, data):
        import struct
        rapport = data[10]
        tr = struct.unpack_from("<f", data, 16)[0]
        carbu = struct.unpack_from("<f", data, 28)[0]
        lumieres = struct.unpack_from("<I", data, 44)[0]
        self.og = (time.monotonic(), rapport, tr, carbu, lumieres)

    # ---------- dessin ----------

    def dessiner(self, page, suivi, vitesse, nb_joueurs):
        self.vu_dessin = time.monotonic()
        img = Image.new("RGB", (800, 480), NOIR)
        self.image = img
        d = ImageDraw.Draw(img)
        maintenant = time.monotonic()
        og = self.og if self.og and maintenant - self.og[0] < 2 else None
        lumieres = og[4] if og else 0
        clignote = int(maintenant / 0.35) % 2 == 0

        # voyants de la coque (bande y 0..72) : clignotants, sinon message reçu
        if lumieres & (DL_SIGNAL_L | DL_SIGNAL_R):
            if lumieres & DL_SIGNAL_L:
                d.rectangle([0, 0, 399, 72], fill=VERT)
            if lumieres & DL_SIGNAL_R:
                d.rectangle([400, 0, 799, 72], fill=VERT)
        elif maintenant - self.dernier_msg < 4 and clignote:
            d.rectangle([0, 0, 799, 72], fill=ORANGE)

        pages = getattr(self, "liste_pages", None) or self.pages()
        page %= len(pages)
        if pages[page] == "objectif":
            self.page_objectif(d)
        elif pages[page] == "sapin":
            self.page_sapin(d)
        elif pages[page] == "messages":
            self.page_messages(d)
        else:
            self.page_cruise(d, suivi, vitesse, nb_joueurs, og)
        # points de page (RC Dash : une seule page, pas de points)
        for i in range(len(pages) if getattr(self, "points_page", True) and len(pages) > 1 else 0):
            c = BLANC if i == page else GRIS_FONCE
            px = 400 - 9 * (len(pages) - 1) + 18 * i
            d.ellipse([px - 5, 362, px + 5, 372], fill=c)
        return img

    def page_cruise(self, d, suivi, vitesse, nb_joueurs, og):
        maintenant = time.monotonic()
        # ---- à gauche : argent + objectif (à la place du GPS, 21/12) ----
        a = self.argent()
        d.rounded_rectangle([20, 90, 300, 356], radius=18, outline=GRIS_FONCE, width=2)
        d.text((160, 112), tr("ARGENT TOTAL"), font=self.f_mini, fill=GRIS, anchor="mm")
        d.text((160, 146), euros(a["total"]), font=self.f_moyen, fill=JAUNE, anchor="mm")
        d.text((36, 184), tr("Banque"), font=self.f_mini, fill=GRIS, anchor="lm")
        d.text((284, 184), euros(a["banque"]), font=self.f_mini, fill=BLANC, anchor="rm")
        d.text((36, 212), tr("Sur moi"), font=self.f_mini, fill=GRIS, anchor="lm")
        d.text((284, 212), euros(a["poche"]), font=self.f_mini, fill=BLANC, anchor="rm")
        if a["objectif"]:
            coul = VERT if a["part"] >= 1 else JAUNE
            d.line([36, 234, 284, 234], fill=GRIS_FONCE, width=2)
            d.text((36, 258), self._court(d, a["nom"] or tr("Objectif"), 170), font=self.f_petit, fill=BLANC, anchor="lm")
            d.text((284, 258), f"{int(a['part'] * 100)} %", font=self.f_petit, fill=coul, anchor="rm")
            self._barre(d, 36, 280, 248, 18, a["part"], coul)
            d.text((160, 326), tr("ATTEINT !") if a["part"] >= 1 else tr("reste") + " " + euros(a["reste"]),
                   font=self.f_mini, fill=coul if a["part"] >= 1 else GRIS, anchor="mm")

        # ---- à droite : serveur, vitesse, rapport ----
        x0 = 320
        bonus = self.valeur_barre("bonus")
        if bonus:
            # bonus en cours à la place du nom du serveur (21/12)
            genre, pct, km, niveau = bonus
            coul = VERT if pct >= 90 else CYAN
            etiquette = f"BONUS {genre}".strip() + (f" {tr('N')}{niveau}" if niveau else "")
            d.text((x0, 102), etiquette, font=self.f_mini, fill=GRIS, anchor="lm")
            xp = x0 + max(104, int(d.textlength(etiquette, font=self.f_mini)) + 12)
            d.text((xp, 102), f"{pct} %", font=self.f_petit, fill=coul, anchor="lm")
            d.text((x0 + 320, 102), (self._dist(km, True) + (" mi" if self._mi() else " km")).replace(".", ","),
                   font=self.f_mini, fill=BLANC, anchor="rm")
            self._barre(d, x0, 122, 320, 12, pct / 100, coul)
        else:
            d.text((x0, 106), (self.serveur or "")[:22], font=self.f_petit, fill=GRIS, anchor="lm")
        # heure du JEU à la place de l'heure réelle (22/12, demande Vinz) : soleil le jour, lune la nuit
        hj = heure_jeu()
        txt_h = f"{int(hj // 3600):02d}:{int(hj % 3600 // 60):02d}"
        d.text((776, 106), txt_h, font=self.f_petit, fill=BLANC, anchor="rm")
        ix = 776 - int(d.textlength(txt_h, font=self.f_petit)) - 18
        iy = 106
        if 6 * 3600 <= hj < 20 * 3600:
            d.ellipse([ix - 9, iy - 9, ix + 9, iy + 9], fill=JAUNE)
        else:
            d.ellipse([ix - 9, iy - 9, ix + 9, iy + 9], fill=(150, 170, 220))
            d.ellipse([ix - 3, iy - 13, ix + 13, iy + 3], fill=NOIR)
        limite = self.info_gps("limite", 10)
        trop_vite = limite is not None and vitesse > limite + 2
        d.text((650, 205), f"{vitesse * (MILE if self._mi() else 1):.0f}", font=self.f_vitesse,
               fill=ROUGE if trop_vite else BLANC, anchor="rm")
        if limite is not None:
            # panneau de limitation (cercle rouge, fond blanc)
            px, py, pr = 720, 170, 42
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=ROUGE)
            d.ellipse([px - pr + 9, py - pr + 9, px + pr - 9, py + pr - 9], fill=BLANC)
            lim_aff = round(limite * MILE / 5) * 5 if self._mi() else limite    # 120 km/h → 75 mph
            d.text((px, py + 1), str(lim_aff), font=self.f_moyen if lim_aff < 100 else self.f_petit,
                   fill=NOIR, anchor="mm")
        lieu = self.info_gps("lieu", 10)
        if lieu:
            while lieu and d.textlength(lieu, font=self.f_mini) > 330:
                lieu = lieu[:-1]
            d.text((322, 272), lieu, font=self.f_mini, fill=GRIS, anchor="lm")
        d.text((662, 245), "mph" if self._mi() else "km/h", font=self.f_petit, fill=GRIS, anchor="lm")
        if getattr(self, "unite", "kmh") == "les_deux":
            d.text((662, 274), f"{vitesse * MILE:.0f} mph", font=self.f_mini, fill=GRIS, anchor="lm")
        if og:
            rapport = og[1]
            txt = "R" if rapport == 0 else ("N" if rapport == 1 else str(rapport - 1))
            # avec le panneau de limitation, le rapport passe à gauche de la vitesse
            d.text((712, 178) if limite is None else (350, 205), txt, font=self.f_rapport, fill=JAUNE, anchor="mm")
            if og[4] & DL_FULLBEAM:
                # à la place de l'heure, sinon il la chevauche (21/12)
                d.rectangle([660, 90, 799, 122], fill=NOIR)
                d.rounded_rectangle([676, 92, 776, 120], radius=6, fill=BLEU)
                d.text((726, 106), "PHARES", font=self.f_mini, fill=NOIR, anchor="mm")

        # ---- ligne du bas : trajet, temps, carburant, voitures ----
        d.line([x0, 288, 776, 288], fill=GRIS_FONCE, width=2)

        def case(x, titre, valeur, coul=BLANC):
            d.text((x, 306), titre, font=self.f_mini, fill=GRIS, anchor="mm")
            d.text((x, 338), valeur, font=self.f_moyen, fill=coul, anchor="mm")

        # 24/12 : plus de CARBU ici (la barre d'essence est juste en dessous) ;
        # ODO de la voiture et TRAJET affichés tous les deux, sans alterner
        odo = self.valeur_barre("odo")
        case(395, tr("ODO") + (" (mi)" if self._mi() else ""), self._dist(odo, True) if odo is not None else "--",
             BLANC if odo is not None else GRIS)
        km = self.distance_m / 1000
        case(560, tr("TRAJET") + (" (mi)" if self._mi() else ""), self._dist(km))
        minutes = int((maintenant - self.arrivee) / 60)
        case(715, tr("EN LIGNE"), f"{minutes // 60}h{minutes % 60:02d}")

    # ---------- unités (v1.4.3) : "kmh", "mph" ou "les_deux" (vitesse en km/h + mph en petit) ----------

    def _mi(self):
        return getattr(self, "unite", "kmh") == "mph"

    def _dist(self, km, toujours_decimale=False):
        """Distance affichée dans l'unité choisie (km, ou miles en mode mph)."""
        v = km * MILE if self._mi() else km
        return f"{v:.1f}" if v < 100 or toujours_decimale else f"{v:.0f}"

    @staticmethod
    def _barre(d, x, y, larg, haut, part, coul):
        d.rounded_rectangle([x, y, x + larg, y + haut], radius=haut // 2, fill=GRIS_FONCE)
        if part > 0:
            d.rounded_rectangle([x, y, x + max(haut, larg * part), y + haut], radius=haut // 2, fill=coul)

    def _court(self, d, texte, larg):
        while texte and d.textlength(texte, font=self.f_petit) > larg:
            texte = texte[:-1]
        return texte

    def page_objectif(self, d):
        a = self.argent()
        coul = VERT if a["part"] >= 1 else JAUNE
        d.text((30, 106), tr("OBJECTIF") + "  " + self._court(d, a["nom"], 300), font=self.f_petit, fill=GRIS, anchor="lm")
        d.text((770, 106), euros(a["objectif"]), font=self.f_petit, fill=BLANC, anchor="rm")
        d.text((30, 158), euros(a["total"]), font=self.f_rapport, fill=coul, anchor="lm")
        d.text((770, 158), f"{int(a['part'] * 100)} %", font=self.f_rapport, fill=coul, anchor="rm")
        self._barre(d, 30, 202, 740, 26, a["part"], coul)
        for x, titre, v in ((30, tr("BANQUE"), a["banque"]), (290, tr("SUR MOI"), a["poche"]), (550, tr("RESTE"), a["reste"])):
            d.text((x, 250), titre, font=self.f_mini, fill=GRIS, anchor="lm")
            d.text((x, 280), euros(v), font=self.f_moyen, fill=BLANC, anchor="lm")
        if a["reste"] > 0:
            km = a["reste"] / NET_STANDARD_KM
            series = math.ceil(a["reste"] / NET_SERIE)
            d.text((30, 314), tr("Bonus standard : environ %d km · %s") % (round(km), duree(km / KM_H)),
                   font=self.f_mini, fill=GRIS, anchor="lm")
            d.text((30, 342), tr("Bonus long : %d série(s) de 1000 km · %s") % (series, duree(series * 1000 / KM_H)),
                   font=self.f_mini, fill=GRIS, anchor="lm")
        elif a["objectif"]:
            d.text((400, 330), tr("OBJECTIF ATTEINT !"), font=self.f_petit, fill=VERT, anchor="mm")

    def page_sapin(self, d):
        """Bonus de Noël : le jour J, rouler J × 10 km rapporte J × 100 €."""
        self._nouveau_jour()
        s = self.sapin
        jour = time.gmtime().tm_mday   # jour du serveur RC = UTC (22/12)
        but = jour * 10
        km = max(0.0, (s.get("dernier") or 0) - (s.get("depart") or 0))
        reclame = bool(s.get("reclame"))
        part = 1.0 if reclame else min(1.0, km / but)
        # le sapin : ses boules s'allument avec les km
        cx = 125
        d.rectangle([cx - 13, 318, cx + 13, 346], fill=(110, 65, 30))
        for haut, bas, larg in ((232, 320, 95), (178, 262, 74), (128, 204, 52)):
            d.polygon([(cx, haut), (cx - larg, bas), (cx + larg, bas)], fill=(0, 105, 50))
        boules = [(-68, 308), (-24, 304), (22, 308), (66, 304), (-44, 280), (2, 276), (44, 278), (-48, 250),
                  (-10, 246), (32, 250), (-24, 220), (18, 216), (-28, 194), (12, 188), (0, 162)]
        teintes = (ROUGE, JAUNE, CYAN, ORANGE)
        allumees = int(part * len(boules) + 1e-6)
        clignote = int(time.monotonic() / 0.6) % 2
        for i, (dx, y) in enumerate(boules):
            coul = teintes[i % 4] if i < allumees else (0, 65, 32)
            if part >= 1 and i % 2 == clignote:
                coul = BLANC
            d.ellipse([cx + dx - 6, y - 6, cx + dx + 6, y + 6], fill=coul)
        etoile = [(cx + (22 if k % 2 == 0 else 9) * math.sin(k * math.pi / 5),
                   120 - (22 if k % 2 == 0 else 9) * math.cos(k * math.pi / 5)) for k in range(10)]
        d.polygon(etoile, fill=JAUNE if part >= 1 else (110, 90, 20))
        # à droite : km du jour et gain
        x0, x1 = 250, 770
        coul = VERT if part >= 1 else JAUNE
        d.text((x0, 106), tr("SAPIN DU ") + time.strftime("%d/%m", time.gmtime()), font=self.f_petit, fill=GRIS, anchor="lm")
        d.text((x1, 106), euros(jour * 100), font=self.f_moyen, fill=coul, anchor="rm")
        fait = f"{but if reclame else min(int(km), 9999)}"
        d.text((x0, 172), fait, font=self.f_rapport, fill=coul, anchor="lm")
        d.text((x0 + d.textlength(fait, font=self.f_rapport) + 14, 180), f"/ {but} km", font=self.f_moyen, fill=BLANC, anchor="lm")
        d.text((x1, 180), f"{int(part * 100)} %", font=self.f_moyen, fill=coul, anchor="rm")
        self._barre(d, x0, 218, x1 - x0, 24, part, coul)
        if reclame:
            d.text((x0, 276), tr("BONUS REÇU !"), font=self.f_moyen, fill=VERT, anchor="lm")
        elif part >= 1:
            d.text((x0, 276), tr("KM FAITS : À RÉCLAMER !"), font=self.f_moyen, fill=VERT, anchor="lm")
        else:
            reste = but - km
            d.text((x0, 276), tr("reste %d km · %s") % (math.ceil(reste), duree(reste / KM_H)), font=self.f_moyen, fill=BLANC, anchor="lm")
        demain = time.gmtime(time.time() + 86400)
        if demain.tm_mon == 12:
            d.text((x0, 326), tr("Demain : %d km = %s") % (demain.tm_mday * 10, euros(demain.tm_mday * 100)),
                   font=self.f_mini, fill=GRIS, anchor="lm")

    def page_messages(self, d):
        d.text((30, 106), tr("MESSAGES DU SERVEUR"), font=self.f_petit, fill=GRIS, anchor="lm")
        d.text((770, 106), (self.serveur or "")[:20], font=self.f_mini, fill=GRIS_FONCE, anchor="rm")
        if not self.messages:
            d.text((400, 230), tr("aucun message pour l'instant"), font=self.f_petit, fill=GRIS_FONCE, anchor="mm")
            return
        # du plus récent (en haut, blanc) au plus ancien, avec retour à la ligne
        lignes = []
        for heure, texte in reversed(self.messages):
            mots, ligne, premiere = texte.split(), "", True
            for mot in mots:
                essai = (ligne + " " + mot).strip()
                if d.textlength(essai, font=self.f_msg) > 650 and ligne:
                    lignes.append((heure if premiere else "", ligne, len(lignes) == 0 or premiere))
                    ligne, premiere = mot, False
                else:
                    ligne = essai
            lignes.append((heure if premiere else "", ligne, premiere))
            if len(lignes) >= 7:
                break
        y = 142
        recent = True
        for i, (heure, ligne, debut) in enumerate(lignes[:7]):
            if heure and i > 0:
                recent = False
            coul = BLANC if recent else GRIS
            if heure:
                d.text((30, y), heure, font=self.f_mini, fill=GRIS_FONCE if not recent else JAUNE, anchor="lm")
            d.text((112, y), ligne, font=self.f_msg, fill=coul, anchor="lm")
            y += 32


if __name__ == "__main__":
    import sys
    c = Cruise("/usr/share/fonts/noto/NotoSans-Bold.ttf", "/usr/share/fonts/noto/NotoSansMono-Bold.ttf")
    c.serveur = "RC Cruise"
    c.distance_m = 12400
    c.arrivee -= 47 * 60
    c.og = (time.monotonic() + 99, 4, 3200.0, 0.62, DL_SIGNAL_L)
    c.voitures = {1: (0, 0, 0.0, 72, time.monotonic() + 99),
                  2: (8, 30, 0.1, 60, time.monotonic() + 99),
                  3: (-20, -50, math.pi, 50, time.monotonic() + 99),
                  4: (70, 40, 1.5, 0, time.monotonic() + 99),
                  5: (5, 9, 0.0, 70, time.monotonic() + 99)}
    for m in ["Bienvenue sur RC Cruise ! Respectez les limitations.",
              "Vous avez gagné 120 € pour ce trajet.",
              "Radar : 87 km/h dans une zone à 50 — amende 250 €"]:
        c.messages.append((time.strftime("%H:%M"), m))
    c.dernier_msg = -99
    t = time.monotonic() + 99
    c.gps = {"limite": (40, t), "lieu": ("Weston Technologies", t)}
    page = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    c.dessiner(page, 1, 72, 14).save(sys.argv[1] if len(sys.argv) > 1 else "cruise.png")
