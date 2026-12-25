"""RC Dash : tableau de bord Reality Cruise par-dessus Live for Speed (Windows / Linux).

Version « copains » de l'écran en jeu de Vinz (lfs-chrono + widget vinz.vocore-jeu, 22-23/12/2026) :
écran cruise (argent, bonus, vitesse, rapport, limitation, odo, essence), barre de régime,
jauge d'essence, témoins (clignotants, phares, antibrouillards, moteur, frein à main),
phares auto la nuit (heure du jeu) et phares coupés moteur arrêté.

Données de LFS : InSim (TCP, port 29999 par défaut) et OutGauge (UDP, port 30000 par défaut).
Argent, bonus, odo, limitation : lus à l'écran (barre du serveur RC) avec tesseract.
"""
import json
import re
import math
import os
import socket
import struct
import sys
import threading
import time

WINDOWS = sys.platform == "win32"
VERSION = "1.5.0"


def dossier_programme():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dossier_donnees():
    if WINDOWS:
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "RC-Dash")
    else:
        base = os.path.expanduser("~/.local/share/rc-dash")
    os.makedirs(base, exist_ok=True)
    return base


DONNEES = dossier_donnees()
os.environ.setdefault("RCDASH_DONNEES", DONNEES)
_tess = os.path.join(dossier_programme(), "tesseract", "tesseract.exe")
if WINDOWS and os.path.exists(_tess):
    os.environ.setdefault("RCDASH_TESSERACT", _tess)
    os.environ.setdefault("TESSDATA_PREFIX", os.path.join(dossier_programme(), "tesseract", "tessdata"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from . import cruise as moteur_cruise  # noqa: E402
from .temoins import symbole  # noqa: E402
from . import langue  # noqa: E402
from .langue import tr  # noqa: E402

POLICES = os.path.join(dossier_programme(), "polices")
POLICE = os.path.join(POLICES, "NotoSans-Bold.ttf")
POLICE_CHIFFRES = os.path.join(POLICES, "NotoSansMono-Bold.ttf")
FICHIER_REGLAGES = os.path.join(DONNEES, "reglages.json")

DEFAUT = {
    "langue": "auto",               # auto (langue de Windows) / fr / en
    "insim_port": 29999,
    "outgauge_port": 30000,
    "relais_outgauge": [],          # autres programmes qui veulent OutGauge (SimHub…)
    "serveurs": ["cruise"],         # mots du nom du serveur qui activent le tableau de bord
    "ecran": None,                  # [x, y, largeur, hauteur] de l'écran de LFS (None = écran principal)
    "position": None,               # [x, y] du tableau de bord (None = en bas au centre)
    "echelle": 1.0,
    "verrouille": False,            # verrouillé = les clics passent au jeu
    "masquer_garage": True,
    "phares_auto": True,
    "phares_allumer_h": 19,
    "phares_eteindre_h": 7,
    "phares_contact": True,
    "alerte_essence_pourcent": 5,
    "rupteurs": {},                 # régime maxi appris par voiture
    "barre_zone": None,             # zones de lecture forcées [x, y, l, h] (None = calcul auto)
    "lieu_zone": None,
    "dossier_lfs": None,
    "pages": ["cruise", "objectif", "sapin", "messages"],
    "unite": "kmh",
    "api_rc": True,                  # v1.5 : argent, distance, bonus et rue lus sur l'API de rcruise.net (toutes les 10 s)
    "compte_lfs": None,              # nom d'utilisateur LFS forcé pour l'API (None = détecté via InSim)
    "verifier_maj": True,            # regarde sur GitHub s'il y a une nouvelle version (au démarrage, puis toutes les 6 h)                  # vitesse : "kmh", "mph" ou "les_deux"   # pages du dash (sapin : en décembre seulement)
    "raccourci_page": "Ctrl+Alt+P",  # Windows : touche « page suivante » (Linux : rc-dash --page)            # dossier de LFS (choisi dans « Configurer LFS »)
}

ISS_GAME = 1
ISF_LOCAL, ISF_MCI = 4, 32
DL_SHIFT, DL_FULLBEAM, DL_HANDBRAKE, DL_PITSPEED = 1, 2, 4, 8
DL_SIGNAL_L, DL_SIGNAL_R, DL_SIGNAL_ANY = 32, 64, 128
DL_ENGINE, DL_FOG_REAR, DL_FOG_FRONT, DL_DIPPED, DL_SIDELIGHTS = 1 << 11, 1 << 12, 1 << 13, 1 << 14, 1 << 16

GULF = ["#8dc8e8"] * 5 + ["#f26722"] * 5 + ["#8dc8e8"] * 5


def paquet(type_, corps=b"", reqi=0):
    taille = 4 + len(corps)
    taille += (-taille) % 4
    corps = corps + b"\0" * (taille - 4 - len(corps))
    return bytes([taille // 4, type_, reqi, 0]) + corps


class Tableau:
    def __init__(self):
        self.R = dict(DEFAUT)
        try:
            self.R.update(json.load(open(FICHIER_REGLAGES, encoding="utf-8")))
        except (OSError, ValueError):
            pass
        langue.choisir(self.R.get("langue"))
        self.verrou = threading.Lock()
        self.sock = None
        self.etat_insim = tr("LFS : en attente (tapez /insim %d dans LFS)") % self.R["insim_port"]
        self.en_jeu = False
        self.suivi = 0
        self.locaux = set()
        self.vitesse = 0.0
        self.og = None                  # (heure, données brutes)
        self.og_vu = 0.0
        self.og_conflit = None          # port OutGauge de cfg.txt pris par un autre programme
        self.demarrage = time.monotonic()
        self.port_occupe = None         # port OutGauge de RC Dash pris par un autre programme
        self.port_lie = None            # port OutGauge réellement écouté par RC Dash
        self.a_recentrer = False
        self.page = 0                   # page affichée (parmi pages_actives())
        self.reco = None                # reconnexion automatique en cours (option cachée)
        self.dernier_serveur = None
        self.page_depuis = 0.0          # heure du dernier changement (nom de la page affiché 2 s)        # Linux : écran du jeu changé → la fenêtre se replace
        self.any_depuis = None
        self.tete = "off"               # phares commandés par RC Dash : off / side / low / high
        self.ffog = self.rfog = False
        self.phares_nuit = None
        self.moteur_coupe_depuis = None
        self.phares_coupes = False
        self.ecran = self.R["ecran"] or ecran_principal()
        self.cruise = moteur_cruise.Cruise(POLICE, POLICE_CHIFFRES, mots=self.R["serveurs"],
                                           barre_zone=self.zone("barre"), lieu_zone=self.zone("lieu"))
        self.fonte = {}
        self.cruise.ecran_jeu = list(self.ecran)
        self.cruise.unite = self.R.get("unite", "kmh")
        self.comptes = {}                       # UCID -> nom d'utilisateur LFS (IS_NCN)
        self.cruise.api_active = bool(self.R.get("api_rc", True))
        self.cruise.compte = self.R.get("compte_lfs") or None
        self.cruise.zones_auto = not (self.R.get("barre_zone") or self.R.get("lieu_zone"))
        self.cruise.points_page = False
        self.maj = None                 # nouvelle version trouvée sur GitHub (ex. "1.4.4")
        self.maj_vue = 0.0
        threading.Thread(target=self.boucle_maj, daemon=True).start()
        threading.Thread(target=self.boucle_insim, daemon=True).start()
        threading.Thread(target=self.boucle_outgauge, daemon=True).start()

    # ---------- réglages ----------

    def sauver(self):
        try:
            tmp = FICHIER_REGLAGES + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.R, f, indent=1, ensure_ascii=False)
            os.replace(tmp, FICHIER_REGLAGES)
        except OSError:
            pass

    # ---------- mise à jour ----------

    PAGE_MAJ = "https://github.com/VinzLinux/rc-dash/releases/latest"

    def boucle_maj(self):
        """Au démarrage puis toutes les 6 h : dernière version publiée sur GitHub (seule requête faite :
        api.github.com, sans aucune donnée envoyée). Désactivable : "verifier_maj": false."""
        import urllib.request
        time.sleep(15)
        while True:
            if self.R.get("verifier_maj", True):
                try:
                    req = urllib.request.Request(
                        "https://api.github.com/repos/VinzLinux/rc-dash/releases/latest",
                        headers={"User-Agent": "RC-Dash/" + VERSION, "Accept": "application/vnd.github+json"})
                    with urllib.request.urlopen(req, timeout=10) as r:
                        tag = json.load(r).get("tag_name", "").lstrip("vV")
                    def num(v):
                        return tuple(int(x) for x in re.findall(r"\d+", v)[:3])
                    if tag and num(tag) > num(VERSION) and tag != self.maj:
                        self.maj, self.maj_vue = tag, time.monotonic()
                        print("mise à jour disponible :", tag, flush=True)
                        if not WINDOWS:
                            try:
                                from .fenetre_gtk import notifier
                                notifier(tr("Mise à jour %s disponible : clic droit sur le dash > Mise à jour") % tag)
                            except Exception:
                                pass
                except Exception as e:
                    print("vérification de mise à jour :", e, flush=True)
            time.sleep(6 * 3600)

    def ouvrir_page_maj(self):
        import webbrowser
        webbrowser.open(self.PAGE_MAJ)

    # ---------- pages ----------

    def pages_actives(self):
        voulues = self.R.get("pages") or ["cruise"]
        res = [p for p in self.cruise.pages() if p == "cruise" or p in voulues]
        return res or ["cruise"]

    def page_suivante(self):
        self.page = (self.page + 1) % len(self.pages_actives())
        self.page_depuis = time.monotonic()

    def choisir_unite(self, unite):
        self.R["unite"] = self.cruise.unite = unite
        self.sauver()

    def basculer_page(self, nom):
        pages = list(self.R.get("pages") or ["cruise"])
        if nom in pages:
            pages.remove(nom)
        else:
            pages.append(nom)
        self.R["pages"] = pages
        self.page = 0
        self.sauver()

    def ecran_du_partage(self, ecran):
        """Linux GNOME/KDE : l'écran choisi dans la fenêtre de partage est celui de LFS."""
        if list(ecran) == list(self.ecran):
            return
        print("écran du jeu = écran partagé :", ecran, flush=True)
        self.R["ecran"] = list(ecran)
        self.R["position"] = None
        self.changer_ecran(ecran)
        self.a_recentrer = True
        self.sauver()

    def changer_ecran(self, ecran):
        """Autre écran pour le jeu (Linux, plusieurs écrans) : les zones lues suivent."""
        self.ecran = list(ecran)
        self.cruise.barre_zone = self.zone("barre")
        self.cruise.lieu_zone = self.zone("lieu")
        self.cruise.ecran_jeu = list(self.ecran)
        if not WINDOWS:
            from . import capture_linux
            m = capture_linux._methode
            if hasattr(m, "ecran"):
                m.ecran = self.ecran

    def zone(self, nom):
        """Zones lues à l'écran, mesurées en 1920x1080 sur l'écran de LFS de Vinz (15/12) :
        barre du serveur = zone 4:3 centrée, 24 px de haut ; case « Location » = bord gauche,
        y 555, 280x65. Mises à l'échelle selon la hauteur de l'écran."""
        force = self.R.get(nom + "_zone")
        if force:
            return tuple(force)
        x, y, w, h = self.ecran
        k = h / 1080
        if nom == "barre":
            larg = h * 4 / 3
            return (round(x + (w - larg) / 2), y, round(larg), max(12, round(24 * k)))
        return (x, round(y + 555 * k), round(280 * k), round(65 * k))

    # ---------- InSim ----------

    def envoyer_commande(self, texte):
        data = texte.encode("latin-1", "replace")[:63]
        with self.verrou:
            if self.sock:
                try:
                    self.sock.sendall(paquet(13, data.ljust(64, b"\0")))       # IS_MST
                    return True
                except OSError:
                    pass
        return False

    def boucle_insim(self):
        while True:
            try:
                s = socket.create_connection(("127.0.0.1", self.R["insim_port"]), timeout=3)
            except OSError:
                self.etat_insim = tr("LFS : en attente (tapez /insim %d dans LFS)") % self.R["insim_port"]
                self.en_jeu = False
                time.sleep(3)
                continue
            try:
                isi = struct.pack("<HHBBH16s16s", 0, ISF_LOCAL | ISF_MCI, 9, 0, 100, b"", b"RC Dash")
                s.sendall(paquet(1, isi, reqi=1))
                s.sendall(bytes([1, 3, 2, 7]))      # TINY_SST : état
                s.sendall(bytes([1, 3, 3, 14]))     # TINY_NPL : joueurs
                s.sendall(bytes([1, 3, 5, 13]))     # TINY_NCN : connexions (nom d'utilisateur, pour l'API)
                s.sendall(bytes([1, 3, 4, 10]))     # TINY_ISM : serveur
                s.settimeout(1)
                with self.verrou:
                    self.sock = s
                self.etat_insim = tr("LFS : connecté")
                self.lire_insim(s)
            except OSError:
                pass
            with self.verrou:
                self.sock = None
            try:
                s.close()
            except OSError:
                pass
            self.cruise.sur_mpe()
            self.en_jeu = False
            self.locaux.clear()
            time.sleep(2)

    # Option cachée (pas dans le menu ni la notice) : "reconnexion_auto": true dans reglages.json.
    # Après « connexion perdue », /join du serveur au bout de 30 s, puis toutes les 60 s (10 essais).
    def connexion_perdue(self, p):
        if not self.R.get("reconnexion_auto"):
            return
        texte = moteur_cruise.sans_codes(p[8:].split(b"\0")[0].decode("latin-1", "replace")).lower()
        if not any(m in texte for m in ("hôte perdue", "hote perdue", "lost connection",
                                         "connection lost", "connection to host lost")):
            return
        serveur = self.cruise.serveur or self.dernier_serveur
        if serveur:
            self.reco = {"serveur": serveur, "essais": 0, "prochain": time.monotonic() + 30}
            print(f"connexion perdue : reconnexion à « {serveur} » dans 30 s", flush=True)

    def reconnexion(self):
        r = self.reco
        if not r or self.cruise.serveur or time.monotonic() < r["prochain"]:
            return
        if r["essais"] >= 10:
            print("reconnexion : abandon après 10 essais", flush=True)
            self.reco = None
            return
        r["essais"] += 1
        r["prochain"] = time.monotonic() + 60
        print(f"reconnexion : essai {r['essais']} → /join {r['serveur']}", flush=True)
        threading.Thread(target=self._rejoindre, args=(r["serveur"],), daemon=True).start()

    def _rejoindre(self, serveur):
        # /join ne marche que depuis l'écran d'entrée ; il remplit « Rejoindre partie spécifique »,
        # puis Entrée (IS_SCH) valide (testé le 24/12)
        for cmd in ("/entry", "/join " + serveur):
            time.sleep(1)
            self.envoyer_commande(cmd)
            time.sleep(2)
        with self.verrou:
            if self.sock:
                try:
                    self.sock.sendall(bytes([2, 6, 0, 0, 13, 0, 0, 0]))   # IS_SCH : Entrée
                except OSError:
                    pass

    def choisir_compte(self):
        """Nom d'utilisateur LFS du joueur local (API rcruise.net) : forcé dans la config, sinon
        celui de la connexion de notre voiture (IS_NPL → UCID → IS_NCN)."""
        compte = self.R.get("compte_lfs") or self.comptes.get(getattr(self, "ucid_local", None))
        if compte and compte != self.cruise.compte:
            self.cruise.compte = compte
            print("compte LFS :", compte, flush=True)

    def lire_insim(self, s):
        tampon = b""
        while True:
            try:
                bloc = s.recv(65536)
                if not bloc:
                    return
                tampon += bloc
            except socket.timeout:
                self.reconnexion()
                continue
            self.reconnexion()
            while tampon and len(tampon) >= tampon[0] * 4 > 0:
                n = tampon[0] * 4
                p, tampon = tampon[:n], tampon[n:]
                t = p[1]
                if t == 3 and p[3] == 0:                    # TINY_NONE : maintien
                    with self.verrou:
                        s.sendall(bytes([1, 3, 0, 0]))
                elif t == 3 and p[3] == 9:                  # TINY_MPE
                    self.cruise.sur_mpe()
                elif t == 10:                               # IS_ISM
                    self.cruise.sur_ism(p)
                    if self.cruise.serveur:
                        self.dernier_serveur = self.cruise.serveur
                    if self.reco:
                        print("reconnexion réussie :", self.cruise.serveur, flush=True)
                        self.reco = None
                elif t == 11:                               # IS_MSO
                    self.connexion_perdue(p)
                    texte = p[8:].split(b"\0")[0].decode("latin-1", "replace").strip().lower()
                    if p[6] == 3 and texte in ("page", "rcdash page", "rc page", "rcpage"):
                        self.page_suivante()                # « /o page » tapé dans LFS (ou touche de message)
                    else:
                        self.cruise.sur_mso(p)
                elif t == 5:                                # IS_STA
                    flags = struct.unpack_from("<H", p, 8)[0]
                    self.en_jeu = bool(flags & ISS_GAME)
                    self.suivi = p[11]
                elif t == 21:                               # IS_NPL
                    if p[5] & 6:
                        self.locaux.discard(p[3])
                    else:
                        self.locaux.add(p[3])
                        self.ucid_local = p[4]              # notre connexion : son nom d'utilisateur sert à l'API
                        self.choisir_compte()
                        # nom du joueur local : pour reconnaître SON bonus du sapin dans les messages
                        nom = moteur_cruise.sans_codes(p[8:32].split(b"\0")[0].decode("latin-1", "replace"))
                        if nom:
                            moteur_cruise.PSEUDO = nom.lower().replace(" ", "")
                elif t == 18 and len(p) >= 28:              # IS_NCN : nom d'utilisateur de chaque connexion
                    self.comptes[p[3]] = p[4:28].split(b"\0")[0].decode("latin-1", "replace").strip()
                    self.choisir_compte()
                elif t in (22, 23):                         # IS_PLP / IS_PLL
                    self.cruise.retirer(p[3])
                elif t == 38:                               # IS_MCI
                    for k in range(p[3]):
                        o = 4 + 28 * k
                        plid = p[o + 4]
                        cx, cy = struct.unpack_from("<ii", p, o + 8)
                        v, cap = struct.unpack_from("<H2xH", p, o + 20)
                        kmh = v * 100 / 32768 * 3.6
                        self.cruise.sur_voiture(plid, cx / 65536, cy / 65536, cap / 32768 * math.pi,
                                                kmh, self.suivi, plid in self.locaux)
                        if plid == self.suivi:
                            self.vitesse = kmh

    # ---------- OutGauge ----------

    def boucle_outgauge(self):
        """OutGauge arrive par jusqu'à trois chemins (24/12) :
        1. le port réglé (30000) ; 2. le port écrit dans cfg.txt de LFS s'il est libre ;
        3. demandé à LFS par InSim (SMALL_SSG), quand cfg.txt n'a pas d'OutGauge."""
        threading.Thread(target=self.boucle_ssg, daemon=True).start()
        threading.Thread(target=self.surveiller_cfg_lfs, daemon=True).start()
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        while True:
            port = self.R["outgauge_port"]
            try:
                u.bind(("127.0.0.1", port))
                break
            except OSError:
                # port pris par un autre programme (LFS Companion de Kriss écoute 30000, 24/12) :
                # « Configurer LFS » choisira un autre port pour RC Dash et renverra OutGauge à l'autre
                if self.port_occupe != port:
                    print("OutGauge : port", port, "déjà pris par un autre programme", flush=True)
                self.port_occupe = port
                time.sleep(3)
        self.port_occupe = None
        self.port_lie = port
        print("OutGauge : écoute du port", port, flush=True)
        self.ecouter_outgauge(u)

    def ecouter_outgauge(self, u):
        relais = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        premier = True
        while True:
            try:
                data = u.recv(256)
            except OSError:
                time.sleep(1)
                continue
            if premier:
                premier = False
                print("OutGauge : données reçues sur le port", u.getsockname()[1], flush=True)
            for port in self.R["relais_outgauge"]:
                try:
                    relais.sendto(data, ("127.0.0.1", int(port)))
                except OSError:
                    pass
            if len(data) < 48:
                continue
            self.cruise.sur_outgauge(data)
            self.og = (time.monotonic(), data)
            montres = struct.unpack_from("<I", data, 44)[0]
            if montres & DL_SIGNAL_ANY:
                self.any_depuis = self.any_depuis or time.monotonic()
            else:
                self.any_depuis = None

    def boucle_ssg(self):
        """2e connexion InSim (LFS en accepte 8) qui demande OutGauge : rien à régler dans cfg.txt.
        LFS l'ignore si OutGauge est déjà réglé dans cfg.txt (vérifié le 24/12)."""
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.bind(("127.0.0.1", 0))
        threading.Thread(target=self.ecouter_outgauge, args=(u,), daemon=True).start()
        port = u.getsockname()[1]
        while True:
            try:
                s = socket.create_connection(("127.0.0.1", self.R["insim_port"]), timeout=3)
            except OSError:
                time.sleep(5)
                continue
            try:
                isi = struct.pack("<HHBBH16s16s", port, 0, 9, 0, 0, b"", b"RC Dash OG")
                s.sendall(paquet(1, isi, reqi=1))
                s.sendall(bytes([2, 4, 0, 2]) + struct.pack("<I", 10))     # IS_SMALL SMALL_SSG
                print("OutGauge : demandé à LFS par InSim (réponse attendue sur le port %d)" % port, flush=True)
                s.settimeout(40)
                while True:
                    p = s.recv(4096)
                    if not p:
                        break
                    if b"\x01\x03\x00\x00" in p:                         # TINY_NONE : maintien
                        s.sendall(bytes([1, 3, 0, 0]))
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
            time.sleep(5)

    def port_pour_lfs(self):
        """Port OutGauge à mettre dans cfg.txt : celui de RC Dash, ou un port libre si un autre
        programme occupe le nôtre (RC Dash basculera dessus tout seul)."""
        if self.port_lie or not self.port_occupe:
            return self.R["outgauge_port"]
        for port in range(30010, 30100):
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                u.bind(("127.0.0.1", port))
            except OSError:
                continue
            finally:
                u.close()
            print("OutGauge : port", self.R["outgauge_port"], "pris par un autre programme → RC Dash prend", port,
                  flush=True)
            self.R["outgauge_port"] = port
            self.sauver()
            return port
        return self.R["outgauge_port"]

    def dossier_lfs(self):
        """Dossier de LFS : celui choisi dans « Configurer LFS », sinon (Linux) celui du LFS.exe lancé."""
        d = self.R.get("dossier_lfs")
        if d and os.path.exists(os.path.join(d, "cfg.txt")):
            return d
        if WINDOWS:
            return None
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    args = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
                except OSError:
                    continue
                for a in args:
                    a = a.decode(errors="replace")
                    if not a.lower().endswith("lfs.exe"):
                        continue
                    # chemin Linux, chemin Wine « Z:\home\… », ou dossier courant du processus
                    # (Proton / Lutris lancent souvent « C:\LFS\LFS.exe » depuis le dossier du jeu)
                    candidats = []
                    if os.path.isabs(a):
                        candidats.append(os.path.dirname(a))
                    if a[1:3] in (":\\", ":/") and a[0].lower() == "z":
                        candidats.append(os.path.dirname(a[2:].replace("\\", "/")))
                    try:
                        candidats.append(os.readlink(f"/proc/{pid}/cwd"))
                    except OSError:
                        pass
                    for d in candidats:
                        if os.path.exists(os.path.join(d, "cfg.txt")):
                            return d
        except OSError:
            pass
        return None

    def surveiller_cfg_lfs(self):
        """Toutes les 15 s : port OutGauge de cfg.txt. Libre → RC Dash l'écoute aussi ;
        pris par un autre programme → message sur le tableau de bord."""
        ecoutes = set()
        while True:
            self.og_conflit = None
            d = self.dossier_lfs()
            if not d and not getattr(self, "dossier_absent_dit", False):
                self.dossier_absent_dit = True
                print("cfg.txt de LFS : dossier de LFS pas trouvé", flush=True)
            if d:
                try:
                    cfg = {}
                    for ligne in open(os.path.join(d, "cfg.txt"), encoding="latin-1"):
                        if ligne.startswith("OutGauge "):
                            mots = ligne.split()
                            if len(mots) >= 3:
                                cfg[mots[1]] = mots[2]
                    port = int(cfg.get("Port", 0))
                    if cfg != getattr(self, "cfg_vu", None):
                        self.cfg_vu = cfg
                        print("cfg.txt de LFS :", d, "· OutGauge", cfg, flush=True)
                    if (cfg.get("Mode", "0") != "0" and port and cfg.get("IP", "127.0.0.1") in ("127.0.0.1", "localhost")
                            and port != self.R["outgauge_port"] and port not in ecoutes):
                        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        try:
                            u.bind(("127.0.0.1", port))
                            ecoutes.add(port)
                            print("OutGauge : port de cfg.txt écouté aussi :", port, flush=True)
                            threading.Thread(target=self.ecouter_outgauge, args=(u,), daemon=True).start()
                        except OSError:
                            u.close()
                            if port not in [int(x) for x in self.R["relais_outgauge"]]:
                                self.og_conflit = port
                except (OSError, ValueError):
                    pass
            time.sleep(15)

    def outgauge(self):
        """(voiture, tr/min, essence %, dispo, montres) ou None si rien depuis 1 s"""
        og = self.og
        if not og or time.monotonic() - og[0] > 1:
            return None
        data = og[1]
        voiture = data[4:8].split(b"\0")[0].decode("latin-1") or "?"
        rpm = struct.unpack_from("<f", data, 16)[0]
        carbu = struct.unpack_from("<f", data, 28)[0] * 100
        dispo, montres = struct.unpack_from("<II", data, 40)
        return voiture, rpm, carbu, dispo, montres

    # ---------- logique ----------

    def actif(self):
        return self.en_jeu and self.cruise.actif()

    def au_volant(self):
        v = self.cruise.voitures.get(self.suivi)
        return self.suivi in self.locaux and v is not None and time.monotonic() - v[4] <= 2

    def commande_phares(self, tete):
        if self.envoyer_commande("/light head " + tete):
            self.tete = tete

    def phares_contact(self, og):
        """og = Cruise.og : (heure, rapport, tr/min, carbu 0..1, lumières).
        Moteur arrêté depuis 1,5 s → phares éteints ; au redémarrage on laisse éteint
        (la nuit, les phares auto rallument les codes)."""
        if not self.R["phares_contact"]:
            return
        if og[2] < 100:
            if self.moteur_coupe_depuis is None:
                self.moteur_coupe_depuis = time.monotonic()
            if time.monotonic() - self.moteur_coupe_depuis < 1.5 or self.phares_coupes:
                return
            allumes = self.tete != "off" or og[4] & (DL_FULLBEAM | DL_DIPPED | DL_SIDELIGHTS)
            self.phares_coupes = True
            if allumes:
                self.commande_phares("off")
        else:
            self.moteur_coupe_depuis = None
            self.phares_coupes = False

    def phares_auto(self, og):
        if not self.R["phares_auto"]:
            return
        if og[2] < 100:
            self.phares_nuit = None
            return
        hj = moteur_cruise.heure_jeu() / 3600
        nuit = not (self.R["phares_eteindre_h"] <= hj < self.R["phares_allumer_h"])
        avant = self.phares_nuit
        if nuit == avant:
            return
        self.phares_nuit = nuit
        if avant is None and not nuit:
            return
        if nuit and og[4] & DL_FULLBEAM:
            return
        self.commande_phares("low" if nuit else "off")

    def lettres(self, og):
        voiture, rpm, carbu, dispo, montres = og
        t = set()
        tete = self.tete
        if dispo & DL_SIDELIGHTS:
            if montres & DL_SIDELIGHTS:
                t.add("P")
        elif tete == "side":
            t.add("P")
        if dispo & DL_DIPPED:
            if montres & DL_DIPPED:
                t.add("C")
        elif tete in ("low", "high"):
            t.add("C")
        if montres & DL_FULLBEAM:
            t.add("H")
        if (montres & DL_FOG_FRONT) if dispo & DL_FOG_FRONT else self.ffog:
            t.add("B")
        if (montres & DL_FOG_REAR) if dispo & DL_FOG_REAR else self.rfog:
            t.add("R")
        if dispo & (DL_SIGNAL_L | DL_SIGNAL_R):
            if montres & DL_SIGNAL_L:
                t.add("G")
            if montres & DL_SIGNAL_R:
                t.add("D")
        elif montres & DL_SIGNAL_ANY:
            allume = True
            if self.any_depuis and time.monotonic() - self.any_depuis > 0.9:
                allume = time.monotonic() % 0.8 < 0.4      # témoin continu : clignotement maison
            if allume:
                t.update("GD")                              # côté inconnu pour ce modèle
        if rpm < 100:
            t.add("M")
        if montres & DL_HANDBRAKE:
            t.add("F")
        if dispo & DL_ENGINE and montres & DL_ENGINE:
            t.add("E")
        if montres & DL_PITSPEED:
            t.add("L")                                      # limiteur des stands
        return t

    def regime(self, og):
        voiture, rpm, carbu, dispo, montres = og
        maxi = self.R["rupteurs"].get(voiture, 0)
        if rpm > maxi + 50 and rpm < 25000:
            self.R["rupteurs"][voiture] = maxi = round(rpm)
            if time.monotonic() - getattr(self, "rupteur_sauve", 0) > 30:
                self.rupteur_sauve = time.monotonic()
                self.sauver()
        maxi = maxi or 7000
        bas, haut = 0.55 * maxi, 0.95 * maxi
        if rpm >= haut or (dispo & DL_SHIFT and montres & DL_SHIFT):
            return 15, True
        n = 0 if rpm <= bas else int((rpm - bas) / (haut - bas) * 15 + 0.5)
        return max(0, min(15, n)), False

    # ---------- image ----------

    def police(self, taille):
        if taille not in self.fonte:
            self.fonte[taille] = ImageFont.truetype(POLICE, taille)
        return self.fonte[taille]

    def image(self, forcer=False):
        """Tableau de bord complet en RGBA, ou None s'il doit être caché."""
        og_brut = self.cruise.og
        og = self.outgauge()
        visible = self.actif() and (self.au_volant() or not self.R["masquer_garage"])
        if visible and og_brut and time.monotonic() - og_brut[0] < 2 and self.au_volant():
            self.phares_contact(og_brut)
            self.phares_auto(og_brut)
        if not visible and not forcer:
            return None
        if self.actif():
            actives = self.pages_actives()
            self.page %= len(actives)
            self.cruise.liste_pages = actives
            self.cruise.points_page = True
            ecran = self.cruise.dessiner(self.page, self.suivi, self.vitesse, 0).crop((0, 72, 800, 378))
        else:
            ecran = Image.new("RGB", (800, 306), (0, 0, 0))
            d = ImageDraw.Draw(ecran)
            d.text((400, 110), "RC DASH", font=self.police(64), fill=(240, 240, 240), anchor="mm")
            d.text((400, 185), self.etat_insim, font=self.police(26), fill=(130, 130, 140), anchor="mm")
            d.text((400, 230), tr("Glisser pour déplacer · molette = taille · clic droit = menu"),
                   font=self.police(22), fill=(130, 130, 140), anchor="mm")
            d.text((400, 265), tr("Ctrl+Alt+D : verrouiller / déverrouiller") if WINDOWS
                   else tr("Relancer RC Dash : verrouiller / déverrouiller"),
                   font=self.police(22), fill=(130, 130, 140), anchor="mm")
        return self.composer(ecran, og)

    def composer(self, ecran, og):
        e = max(0.4, min(3.0, self.R["echelle"])) * 2            # dessiné 2x puis réduit
        S = lambda v: max(1, round(v * e))                         # noqa: E731
        col, gap = 34, 6
        ecr_w, ecr_h = 464 + 8, 177 + 8
        barre_h, carbu_h = 16, 14
        W = ecr_w + 2 * (col + gap)
        H = barre_h + gap + ecr_h + gap + carbu_h
        img = Image.new("RGBA", (S(W), S(H)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        x0 = col + gap
        maintenant = time.monotonic()
        lettres = self.lettres(og) if og else set()
        carbu = og[2] if og else None
        alerte = carbu is not None and carbu <= self.R["alerte_essence_pourcent"]
        clig = int(maintenant / 0.4) % 2 == 0

        def boite(x, y, w, h, r, fond, alpha=217, bord=None):
            d.rounded_rectangle([S(x), S(y), S(x + w) - 1, S(y + h) - 1], radius=S(r),
                                fill=_rgba(fond, alpha), outline=_rgba(bord, 255) if bord else None,
                                width=S(2) if bord else 0)

        # OutGauge absent alors qu'on roule sur RC : dire quoi faire
        if not og and self.actif() and time.monotonic() - self.demarrage > 10:
            boite(x0, 0, ecr_w, barre_h, 6, "#000000")
            conflit = self.og_conflit or self.port_occupe
            if conflit:
                texte = tr("OutGauge pris par un autre programme (port %d) : clic droit > Configurer LFS") % conflit
            else:
                texte = tr("OutGauge : rien reçu de LFS : clic droit > Configurer LFS")
            d.text((S(x0 + ecr_w / 2), S(barre_h / 2)), texte, font=self.police(S(10.5)),
                   fill="#ffb000", anchor="mm")
        # barre de régime
        if og:
            boite(x0, 0, ecr_w, barre_h, 6, "#000000")
            n, rouge = self.regime(og)
            clig_rouge = int(maintenant / 0.062) % 2 == 0
            lw = (ecr_w - 16 - 14 * 4) / 15
            pit = "L" in lettres                            # limiteur des stands : bleu / orange qui s'échangent
            phase = int(maintenant / 0.25) % 2 == 1
            for i in range(15):
                if pit:
                    c = "#f26722" if (i % 2 == 0) != phase else "#8dc8e8"
                else:
                    c = ("#f26722" if clig_rouge else "#1a1a1e") if rouge else (GULF[i] if i < n else "#1a1a1e")
                lx = x0 + 8 + i * (lw + 4)
                d.rounded_rectangle([S(lx), S(3), S(lx + lw), S(barre_h - 3)], radius=S(3), fill=c)
        # écran
        ey = barre_h + gap
        boite(x0, ey, ecr_w, ecr_h, 10, "#000000", 235, "#2a2a30")
        petit = ecran.resize((S(464), S(177)), Image.LANCZOS)
        img.paste(petit, (S(x0 + 4), S(ey + 4)))
        if alerte and clig:
            calque = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(calque).rounded_rectangle([S(x0), S(ey), S(x0 + ecr_w), S(ey + ecr_h)],
                                                     radius=S(10), fill=(255, 200, 0, 153))
            img = Image.alpha_composite(img, calque)
            d = ImageDraw.Draw(img)
        # jauge d'essence
        cy = ey + ecr_h + gap
        if og:
            boite(x0, cy, ecr_w, carbu_h, 6, "#000000")
            if carbu <= 5:
                coul = "#ffc800" if clig else "#1a1a1e"
            else:
                coul = "#ff2d2d" if carbu < 10 else "#ffc800" if carbu < 20 else "#00dc5a"
            texte = f"{tr('Carbu')} {carbu:.0f} %"
            f = self.police(S(11))
            tw = d.textlength(texte, font=f) / e
            larg = ecr_w - 16 - tw - 8
            d.rounded_rectangle([S(x0 + 8), S(cy + 3), S(x0 + 8 + larg), S(cy + carbu_h - 3)], radius=S(3), fill="#1a1a1e")
            if carbu > 0:
                d.rounded_rectangle([S(x0 + 8), S(cy + 3), S(x0 + 8 + max(3, larg * min(100, carbu) / 100)),
                                     S(cy + carbu_h - 3)], radius=S(3), fill=coul)
            d.text((S(x0 + ecr_w - 8), S(cy + carbu_h / 2)), texte, font=f,
                   fill=coul if carbu <= 20 else "#f0f0f0", anchor="rm")
        # nouvelle version : 20 s à l'arrivée, puis tant que le dash est déverrouillé
        if self.maj and (maintenant - self.maj_vue < 20 or not self.R["verrouille"]):
            boite(x0, cy, ecr_w, carbu_h, 6, "#000000")
            d.text((S(x0 + ecr_w / 2), S(cy + carbu_h / 2)),
                   tr("Mise à jour %s disponible : clic droit > Mise à jour") % self.maj,
                   font=self.police(S(10.5)), fill="#2fd0ff", anchor="mm")
        if og:
            # colonnes de témoins
            for cote, genres in ((0, "GCPBF"), (1, "DHRML")):
                cx = 0 if cote == 0 else W - col
                boite(cx, ey, col, ecr_h, 8, "#000000")
                hauteur = 5 * 28 + 4 * 6                    # même départ des 2 côtés : clignotants alignés
                yy = ey + (ecr_h - hauteur) / 2
                for g in genres:
                    s = symbole(g, g in lettres, S(28), interieur=(g == "M" and "E" in lettres), police=POLICE)
                    img.alpha_composite(s, (S(cx + 3), S(yy)))
                    yy += 34
        return img.resize((round(img.width / 2), round(img.height / 2)), Image.LANCZOS)


def _rgba(c, a):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)


def ecran_principal():
    if WINDOWS:
        import ctypes
        u = ctypes.windll.user32
        return [0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1)]
    try:                                # Linux : écran principal vu par GTK
        from .fenetre_gtk import ecran_principal as principal_gtk
        return principal_gtk()
    except Exception:
        return [0, 0, 1920, 1080]
