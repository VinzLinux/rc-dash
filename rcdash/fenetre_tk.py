"""Aperçu Linux (tests) : même tableau de bord dans une fenêtre tkinter ordinaire."""
import threading
import tkinter as tk

from PIL import Image, ImageTk


class FenetreTk:
    def __init__(self, t, actions):
        self.t = t
        self.actions = actions
        self.root = tk.Tk()
        self.root.title("RC Dash (aperçu)")
        self.root.configure(bg="#304050")
        self.lab = tk.Label(self.root, bg="#304050")
        self.lab.pack()
        self.lab.bind("<Button-3>", self.menu)
        self.lab.bind("<Button-4>", lambda e: self.changer_echelle(1.08))
        self.lab.bind("<Button-5>", lambda e: self.changer_echelle(1 / 1.08))
        self.visible = True
        self.photo = None
        self.dialogue = lambda fn: threading.Thread(target=fn, daemon=True).start()
        self.message = lambda texte: print(texte, flush=True)
        self.root.after(100, self.tick)

    def basculer_verrou(self):
        self.t.R["verrouille"] = not self.t.R["verrouille"]
        self.t.sauver()

    def changer_echelle(self, k):
        self.t.R["echelle"] = round(max(0.4, min(3.0, self.t.R["echelle"] * k)), 3)
        self.t.sauver()

    def quitter(self):
        self.root.destroy()

    def menu(self, e):
        m = tk.Menu(self.root, tearoff=0)
        for a in self.actions(self.t, self):
            if a is None:
                m.add_separator()
            else:
                texte, fn, coche = a
                m.add_command(label=("✔ " if coche else "   ") + texte, command=fn,
                              state="normal" if fn else "disabled")
        m.tk_popup(e.x_root, e.y_root)

    def tick(self):
        img = self.t.image(forcer=not self.t.R["verrouille"])
        if img is None:
            img = Image.new("RGBA", (200, 40), (0, 0, 0, 0))
        fond = Image.new("RGBA", img.size, (48, 64, 80, 255))
        self.photo = ImageTk.PhotoImage(Image.alpha_composite(fond, img))
        self.lab.configure(image=self.photo)
        self.root.after(100, self.tick)


def lancer(t, actions):
    FenetreTk(t, actions).root.mainloop()
