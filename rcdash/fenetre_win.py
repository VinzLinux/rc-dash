"""Fenêtre Windows du tableau de bord : calque transparent (UpdateLayeredWindow, alpha par pixel),
toujours au-dessus, sans bordure ni bouton dans la barre des tâches.

Déverrouillé : on la glisse à la souris, molette = taille, clic droit = menu.
Verrouillé (Ctrl+Alt+D) : les clics passent au jeu, affichée seulement sur RC au volant.
"""
import ctypes
import threading
from ctypes import wintypes as W

import numpy as np

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

WS_POPUP = 0x80000000
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOPMOST = 0x80000, 0x20, 0x8
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x80, 0x08000000
GWL_EXSTYLE = -20
WM_DESTROY, WM_TIMER, WM_HOTKEY, WM_NCHITTEST = 0x2, 0x113, 0x312, 0x84
WM_EXITSIZEMOVE, WM_MOUSEWHEEL, WM_NCRBUTTONUP, WM_RBUTTONUP, WM_CONTEXTMENU = 0x232, 0x20A, 0xA5, 0x205, 0x7B
WM_APP = 0x8000
HTCAPTION = 2
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4
MF_STRING, MF_CHECKED, MF_SEPARATOR, MF_GRAYED = 0, 8, 0x800, 1
TPM_RETURNCMD, TPM_RIGHTBUTTON = 0x100, 2
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 1, 2, 0x4000
HWND_TOPMOST = W.HWND(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 1, 2, 0x10


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", W.UINT), ("style", W.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE),
                ("hIcon", W.HICON), ("hCursor", W.HANDLE), ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR), ("hIconSm", W.HICON)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                ("biClrImportant", W.DWORD)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


user32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
user32.CreateWindowExW.restype = W.HWND
user32.GetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, ctypes.POINTER(W.POINT), ctypes.POINTER(W.SIZE), W.HDC,
                                       ctypes.POINTER(W.POINT), W.COLORREF, ctypes.POINTER(BLENDFUNCTION), W.DWORD]
user32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
user32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
user32.SetWindowPos.argtypes = [W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT]
user32.MessageBoxW.argtypes = [W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT]
user32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]
user32.FindWindowW.restype = W.HWND
gdi32.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD]
gdi32.CreateDIBSection.restype = W.HBITMAP
gdi32.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
gdi32.SelectObject.restype = W.HGDIOBJ
gdi32.DeleteObject.argtypes = [W.HGDIOBJ]
gdi32.CreateCompatibleDC.argtypes = [W.HDC]
gdi32.CreateCompatibleDC.restype = W.HDC
gdi32.DeleteDC.argtypes = [W.HDC]
user32.GetDC.restype = W.HDC
user32.ReleaseDC.argtypes = [W.HWND, W.HDC]


def dpi_reel():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def touche(texte):
    """« Ctrl+Alt+P » → (modificateurs, code de touche) pour RegisterHotKey ; None si illisible."""
    mods, vk = 0, None
    for morceau in texte.replace(" ", "").split("+"):
        m = morceau.lower()
        if m in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif m == "alt":
            mods |= MOD_ALT
        elif m in ("shift", "maj"):
            mods |= 4
        elif m in ("win", "super"):
            mods |= 8
        elif len(m) == 1 and m.isalnum():
            vk = ord(m.upper())
        elif m.startswith("f") and m[1:].isdigit() and 1 <= int(m[1:]) <= 24:
            vk = 0x6F + int(m[1:])
        elif m.startswith("num") and m[3:].isdigit() and len(m) == 4:
            vk = 0x60 + int(m[3:])                  # pavé numérique
        else:
            return None
    return (mods, vk) if vk else None


def envoyer_page():
    """2e lancement avec --page : la fenêtre déjà ouverte passe à la page suivante."""
    h = user32.FindWindowW("RCDashFenetre", None)
    if h:
        user32.PostMessageW(h, WM_APP + 1, 0, 0)
    return bool(h)


def deja_lance():
    kernel32.CreateMutexW(None, False, "RC-Dash-une-seule-fois")
    return ctypes.get_last_error() == 183


def message(texte, titre="RC Dash"):
    user32.MessageBoxW(None, texte, titre, 0x40)


class Fenetre:
    def __init__(self, tableau, actions):
        self.t = tableau
        self.actions = actions          # liste (texte, fonction, coché?) pour le menu ; None = séparateur
        self.visible = False
        self.taille = (0, 0)
        self._proc = WNDPROC(self.wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32646))     # flèches de déplacement
        wc.lpszClassName = "RCDashFenetre"
        user32.RegisterClassExW(ctypes.byref(wc))
        x, y = self.t.R["position"] or (0, 0)
        self.hwnd = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            "RCDashFenetre", "RC Dash", WS_POPUP, int(x), int(y), 10, 10, None, None, hinst, None)
        self.appliquer_verrou()
        user32.RegisterHotKey(self.hwnd, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("D"))
        t = touche(self.t.R.get("raccourci_page") or "")
        if t:
            user32.RegisterHotKey(self.hwnd, 2, t[0] | MOD_NOREPEAT, t[1])
        user32.SetTimer(self.hwnd, 1, 100, None)

    # ---------- état ----------

    def appliquer_verrou(self):
        ex = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        if self.t.R["verrouille"]:
            ex |= WS_EX_TRANSPARENT
        else:
            ex &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex)

    def basculer_verrou(self):
        self.t.R["verrouille"] = not self.t.R["verrouille"]
        self.appliquer_verrou()
        self.t.sauver()

    def noter_position(self):
        r = W.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        self.t.R["position"] = [r.left, r.top]
        self.t.sauver()

    def changer_echelle(self, facteur):
        self.t.R["echelle"] = round(max(0.4, min(3.0, self.t.R["echelle"] * facteur)), 3)
        self.t.sauver()

    # ---------- dessin ----------

    def afficher(self, img):
        if img is None:
            if self.visible:
                user32.ShowWindow(self.hwnd, SW_HIDE)
                self.visible = False
            return
        w, h = img.size
        a = np.asarray(img, dtype=np.uint16)
        alpha = a[..., 3:4]
        bgra = np.concatenate([a[..., 2::-1] * alpha // 255, alpha], axis=2).astype(np.uint8)
        bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        ecran = user32.GetDC(None)
        mem = gdi32.CreateCompatibleDC(ecran)
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(ecran, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        ctypes.memmove(bits, bgra.tobytes(), w * h * 4)
        ancien = gdi32.SelectObject(mem, hbmp)
        if self.t.R["position"] is None:
            ex, ey, ew, eh = self.t.ecran
            self.t.R["position"] = [ex + (ew - w) // 2, ey + eh - h - 40]
        pos = None
        if not self.visible or (w, h) != self.taille:
            # première apparition / nouvelle taille : position enregistrée (coin haut-gauche)
            pos = W.POINT(*[int(v) for v in self.t.R["position"]])
        user32.UpdateLayeredWindow(self.hwnd, ecran, ctypes.byref(pos) if pos else None, ctypes.byref(W.SIZE(w, h)),
                                   mem, ctypes.byref(W.POINT(0, 0)), 0,
                                   ctypes.byref(BLENDFUNCTION(0, 0, 255, 1)), 2)
        gdi32.SelectObject(mem, ancien)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, ecran)
        self.taille = (w, h)
        if not self.visible:
            user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
            self.visible = True
        user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def tick(self):
        try:
            img = self.t.image(forcer=not self.t.R["verrouille"])
        except Exception as e:          # un souci de dessin ne doit pas tuer la fenêtre
            print("dessin :", e, flush=True)
            return
        self.afficher(img)

    # ---------- menu ----------

    def menu(self):
        h = user32.CreatePopupMenu()
        fonctions = {}
        for i, a in enumerate(self.actions(), start=100):
            if a is None:
                user32.AppendMenuW(h, MF_SEPARATOR, 0, None)
                continue
            texte, fn, coche = a
            user32.AppendMenuW(h, MF_STRING | (MF_CHECKED if coche else 0) | (MF_GRAYED if fn is None else 0), i, texte)
            fonctions[i] = fn
        p = W.POINT()
        user32.GetCursorPos(ctypes.byref(p))
        user32.SetForegroundWindow(self.hwnd)
        choix = user32.TrackPopupMenu(h, TPM_RETURNCMD | TPM_RIGHTBUTTON, p.x, p.y, 0, self.hwnd, None)
        user32.DestroyMenu(h)
        if choix in fonctions and fonctions[choix]:
            fonctions[choix]()

    # ---------- messages Windows ----------

    def wndproc(self, hwnd, msg, wp, lp):
        try:
            if msg == WM_TIMER:
                self.tick()
                return 0
            if msg == WM_NCHITTEST and not self.t.R["verrouille"]:
                return HTCAPTION                    # toute la fenêtre sert de poignée
            if msg == WM_EXITSIZEMOVE:
                self.noter_position()
                return 0
            if msg in (WM_NCRBUTTONUP, WM_RBUTTONUP, WM_CONTEXTMENU):
                self.menu()
                return 0
            if msg == WM_MOUSEWHEEL:
                cran = ctypes.c_short(wp >> 16).value
                self.changer_echelle(1.08 if cran > 0 else 1 / 1.08)
                return 0
            if msg == WM_HOTKEY:
                if wp == 2:
                    self.t.page_suivante()
                else:
                    self.basculer_verrou()
                return 0
            if msg == WM_APP:
                self.tick()
                return 0
            if msg == WM_APP + 1:                   # « RC Dash.exe --page » lancé à côté
                self.t.page_suivante()
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception as e:
            print("fenêtre :", e, flush=True)
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def quitter(self):
        user32.DestroyWindow(self.hwnd)

    def boucle(self):
        m = W.MSG()
        while user32.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(m))
            user32.DispatchMessageW(ctypes.byref(m))


def dialogue(fonction):
    """Lance une petite fenêtre tkinter (saisie) dans son propre fil."""
    threading.Thread(target=fonction, daemon=True).start()
