import tkinter as tk
from tkinter import ttk
import numpy as np


LETTER = [
    [(0, -1.5), (1, -1.5), (1, 0), (7, 0), (7, -1.5), (8, -1.5), (8, 1),
     (6.5, 1), (6.5, 6), (1.5, 6), (1.5, 1), (0, 1)],
    [(2.5, 1), (5.5, 1), (5.5, 5), (2.5, 5)],
]
DEPTH = 1.5


def build_letter():
    contours = [np.array(c, float) for c in LETTER]
    center = contours[0].mean(axis=0)
    verts, edges, walls, caps, wsign, off = [], [], [], [], [], 0
    for ci, poly in enumerate(contours):
        poly = poly - center
        n = len(poly)
        area = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
        sg = (1 if area > 0 else -1) * (1 if ci == 0 else -1)
        for z in (-DEPTH / 2, DEPTH / 2):
            verts += [(x, y, z) for x, y in poly]
        for i in range(n):
            j = (i + 1) % n
            edges += [(off + i, off + j), (off + n + i, off + n + j), (off + i, off + n + i)]
            walls.append((off + i, off + j, off + n + j, off + n + i))
            wsign.append(sg)
        caps.append((ci, list(range(off, off + n)), list(range(off + n, off + 2 * n))))
        off += 2 * n
    return np.array(verts), edges, walls, caps, wsign


def scale_m(sx, sy, sz):
    return np.diag([sx, sy, sz, 1.0])


def translate_m(tx, ty, tz):
    m = np.eye(4)
    m[:3, 3] = [tx, ty, tz]
    return m


def rotate_axis_m(axis, angle_deg, point=(0, 0, 0)):
    a = np.array(axis, float)
    if np.linalg.norm(a) < 1e-12:
        raise ValueError("нулевой вектор оси")
    x, y, z = a / np.linalg.norm(a)
    t = np.radians(angle_deg)
    c, s = np.cos(t), np.sin(t)
    k = 1 - c
    r = np.eye(4)
    r[:3, :3] = [
        [c + x * x * k,     x * y * k - z * s, x * z * k + y * s],
        [y * x * k + z * s, c + y * y * k,     y * z * k - x * s],
        [z * x * k - y * s, z * y * k + x * s, c + z * z * k],
    ]
    p = np.array(point, float)
    return translate_m(*p) @ r @ translate_m(*(-p))


PROJ = {
    "Oxy": (0, 1, np.diag([1, 1, 0, 1.0])),
    "Oxz": (0, 2, np.diag([1, 0, 1, 1.0])),
    "Oyz": (1, 2, np.diag([0, 1, 1, 1.0])),
}


def fmt(m):
    return "\n".join(" ".join(f"{v:8.3f}" for v in row) for row in m)


def hexcolor(r, g, b):
    return "#%02x%02x%02x" % (int(r), int(g), int(b))


class App:
    BG = "#f4f6fa"

    def __init__(self, root):
        self.root = root
        root.title("Лабораторная работа 6: буква «Д»")
        root.configure(bg=self.BG)
        self.fullscreen = True
        self.set_fullscreen(True)
        root.bind("<F11>", lambda e: self.set_fullscreen(not self.fullscreen))
        root.bind("<Escape>", lambda e: self.set_fullscreen(False))

        self.yaw, self.pitch = 30.0, -20.0
        self.cum = np.eye(4)
        self.drag = None
        self.base, self.edges, self.walls, self.caps, self.wsign = build_letter()
        self.verts = self.base.copy()

        root.columnconfigure(0, weight=5)
        root.columnconfigure(1, weight=2)
        root.columnconfigure(2, weight=0)
        root.rowconfigure(0, weight=1)

        self.main = tk.Canvas(root, bg="white", highlightthickness=1,
                              highlightbackground="#c8cdd8")
        self.main.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        self.main.bind("<ButtonPress-1>", self.on_press)
        self.main.bind("<B1-Motion>", self.on_drag)
        self.main.bind("<Configure>", lambda e: self.redraw())

        mid = tk.Frame(root, bg=self.BG)
        mid.grid(row=0, column=1, sticky="nsew", padx=4, pady=8)
        mid.columnconfigure(0, weight=1)
        self.pc = {}
        for i, name in enumerate(PROJ):
            mid.rowconfigure(i, weight=1)
            c = tk.Canvas(mid, bg="white", width=260, height=150,
                          highlightthickness=1, highlightbackground="#c8cdd8")
            c.grid(row=i, column=0, sticky="nsew", pady=3)
            c.bind("<Configure>", lambda e: self.redraw())
            self.pc[name] = c

        right = tk.Frame(root, bg=self.BG)
        right.grid(row=0, column=2, sticky="ns", padx=(4, 8), pady=8)
        self.build_controls(right)
        self.redraw()

    def set_fullscreen(self, on):
        self.fullscreen = on
        try:
            self.root.attributes("-fullscreen", on)
        except tk.TclError:
            pass
        if not on:
            try:
                self.root.state("zoomed")
            except tk.TclError:
                self.root.geometry("1400x800")


    def build_controls(self, parent):
        self.ent = {}

        def group(title, fields, button, cmd):
            lf = ttk.LabelFrame(parent, text=title)
            lf.pack(fill="x", pady=4)
            for k, (key, label, d) in enumerate(fields):
                ttk.Label(lf, text=label, width=3).grid(row=k // 3, column=2 * (k % 3), padx=(6, 0), pady=2)
                e = ttk.Entry(lf, width=6)
                e.insert(0, str(d))
                e.grid(row=k // 3, column=2 * (k % 3) + 1, padx=(0, 4))
                self.ent[key] = e
            if button:
                ttk.Button(lf, text=button, command=cmd).grid(
                    row=10, column=0, columnspan=6, sticky="ew", padx=6, pady=4)

        group("Масштабирование", [("sx", "sx", 1.5), ("sy", "sy", 1.5), ("sz", "sz", 1.5)],
              "Применить", self.do_scale)
        group("Перенос", [("tx", "tx", 2), ("ty", "ty", 1), ("tz", "tz", 0)],
              "Применить", self.do_move)
        group("Вращение вокруг произвольной оси",
              [("ax", "ax", 1), ("ay", "ay", 1), ("az", "az", 0),
               ("px", "px", 0), ("py", "py", 0), ("pz", "pz", 0),
               ("ang", "φ°", 30)],
              "Повернуть", self.do_rot)
        ttk.Label(parent, text="a = (ax, ay, az) - направление оси,\n"
                               "p = (px, py, pz) - точка, через которую ось проходит.\n"
                               "Ось показана на сцене пунктиром.",
                  foreground="#555").pack(anchor="w")
        self.opaque = tk.BooleanVar(value=False)
        ttk.Checkbutton(parent, text="Непрозрачная (скрыть невидимые линии)",
                        variable=self.opaque, command=self.redraw).pack(anchor="w", pady=2)
        ttk.Button(parent, text="Сброс модели", command=self.reset).pack(fill="x", pady=6)

        self.txt = tk.Text(parent, width=44, height=22, font=("Courier", 9), wrap="none")
        self.txt.pack(fill="both", expand=True)
        for e in self.ent.values():
            e.bind("<KeyRelease>", lambda ev: self.redraw())

    def val(self, key):
        return float(self.ent[key].get().replace(",", "."))


    def apply(self, m, title):
        h = np.hstack([self.verts, np.ones((len(self.verts), 1))])
        self.verts = (m @ h.T).T[:, :3]
        self.cum = m @ self.cum
        self.txt.delete("1.0", "end")
        self.txt.insert("end", f"{title}\n\nМатрица преобразования:\n{fmt(m)}\n\n"
                               f"Итоговая матрица (все\nпреобразования с начала/сброса):\n{fmt(self.cum)}\n")
        self.redraw()

    def do_scale(self):
        try:
            self.apply(scale_m(self.val("sx"), self.val("sy"), self.val("sz")), "Масштабирование")
        except ValueError as e:
            self.err(e)

    def do_move(self):
        try:
            self.apply(translate_m(self.val("tx"), self.val("ty"), self.val("tz")), "Перенос")
        except ValueError as e:
            self.err(e)

    def do_rot(self):
        try:
            m = rotate_axis_m((self.val("ax"), self.val("ay"), self.val("az")), self.val("ang"),
                              (self.val("px"), self.val("py"), self.val("pz")))
            self.apply(m, "Вращение вокруг оси: T(p)·R·T(-p)")
        except ValueError as e:
            self.err(e)

    def err(self, e):
        self.txt.delete("1.0", "end")
        self.txt.insert("end", f"Ошибка ввода: {e}")

    def reset(self):
        self.verts = self.base.copy()
        self.cum = np.eye(4)
        self.txt.delete("1.0", "end")
        self.redraw()


    def on_press(self, e):
        self.drag = (e.x, e.y)

    def on_drag(self, e):
        dx, dy = e.x - self.drag[0], e.y - self.drag[1]
        self.drag = (e.x, e.y)
        self.yaw += dx * 0.5
        self.pitch = max(-89, min(89, self.pitch + dy * 0.5))
        self.redraw()

    def view_matrix(self):
        a, b = np.radians(self.yaw), np.radians(self.pitch)
        ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
        return rx @ ry

    def to_screen(self, pts, w, h, scale, dist=70):
        p = np.asarray(pts, float) @ self.view_matrix().T
        k = dist / (dist - p[:, 2])
        return np.column_stack([w / 2 + p[:, 0] * k * scale, h / 2 - p[:, 1] * k * scale]), p[:, 2]

    def cap_polys(self):
        res = []
        for side in (1, 2):
            poly = []
            for cap in self.caps:
                ring = cap[side]
                poly += ring + [ring[0]]
            res.append(poly)
        return res

    def visible_faces(self, dv):
        V = self.verts
        dsgn = 1.0 if np.linalg.det(self.cum[:3, :3]) >= 0 else -1.0
        res = []
        for q, sg in zip(self.walls, self.wsign):
            q = list(q)
            p = V[q]
            nrm = np.cross(p[1] - p[0], p[3] - p[0]) * sg * dsgn
            if nrm @ dv > -1e-9:
                res.append((float(V[q].mean(axis=0) @ dv), q))
        res.sort(key=lambda t: t[0])
        outer = self.caps[0]
        cap = None
        for side in (1, 2):
            pts = V[outer[side]]
            w = np.zeros(3)
            for k in range(len(pts)):
                p, q2 = pts[k], pts[(k + 1) % len(pts)]
                w += np.array([(p[1] - q2[1]) * (p[2] + q2[2]),
                               (p[2] - q2[2]) * (p[0] + q2[0]),
                               (p[0] - q2[0]) * (p[1] + q2[1])])
            nrm = (-w if side == 1 else w) * dsgn
            if nrm @ dv > 1e-9:
                cap = side
        return [q for _, q in res], cap


    def redraw(self):
        self.draw_main()
        for name, (iu, iv, P) in PROJ.items():
            self.draw_proj(self.pc[name], name, iu, iv, P)

    def draw_main(self):
        c = self.main
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 10:
            return
        sc = min(w, h) / 30
        V = self.verts
        scr, depth = self.to_screen(V, w, h, sc)


        floor = min(-8.0, V[:, 1].min() - 0.5)
        light = np.array([0.4, -1.0, -0.3])
        t = (floor - V[:, 1]) / light[1]
        shadow3 = V + t[:, None] * light
        sh, _ = self.to_screen(shadow3, w, h, sc)
        gx = np.array([[-14, floor, -14], [14, floor, -14], [14, floor, 14], [-14, floor, 14]], float)
        gs, _ = self.to_screen(gx, w, h, sc)
        c.create_polygon(*gs.flatten(), fill="#eef1f6", outline="#d5dae4")
        SH = "#b9bfcc"
        for q in self.walls:
            c.create_polygon(*sh[list(q)].flatten(), fill=SH, outline=SH)
        for cap in self.cap_polys():
            c.create_polygon(*sh[cap].flatten(), fill=SH, outline="")


        o, _ = self.to_screen(np.zeros((1, 3)), w, h, sc)
        for name, v, col in (("X", (12, 0, 0), "#d33"), ("Y", (0, 12, 0), "#2a2"), ("Z", (0, 0, 12), "#33d")):
            e, _ = self.to_screen(np.array([v], float), w, h, sc)
            c.create_line(*o[0], *e[0], fill=col, width=2, arrow="last")
            c.create_text(e[0][0] + 9, e[0][1] - 9, text=name, fill=col, font=("Arial", 12, "bold"))


        try:
            a = np.array([self.val("ax"), self.val("ay"), self.val("az")])
            p = np.array([self.val("px"), self.val("py"), self.val("pz")])
            if np.linalg.norm(a) > 1e-9:
                a = a / np.linalg.norm(a)
                ends, _ = self.to_screen(np.array([p - 14 * a, p + 14 * a]), w, h, sc)
                c.create_line(*ends[0], *ends[1], fill="#c0c", dash=(6, 4), width=2)
        except ValueError:
            pass


        light_view = np.array([-0.4, 0.6, 0.7])
        light_view /= np.linalg.norm(light_view)
        R = self.view_matrix()

        def shade(nrm):
            n = np.linalg.norm(nrm)
            if n < 1e-12:
                return "#999999"
            d = abs(float((R @ (nrm / n)) @ light_view))
            g = 90 + 130 * d
            return hexcolor(g * 0.78, g * 0.86, g)

        opaque = self.opaque.get()
        EDGE = "#1b2440"
        dsgn = 1.0 if np.linalg.det(self.cum[:3, :3]) >= 0 else -1.0
        pv = V @ R.T
        cam = np.array([0.0, 0.0, 70.0])

        def facing(nrm, pt_view):
            return float((R @ nrm) @ (cam - pt_view)) > 0


        walls = []
        for q, sg in zip(self.walls, self.wsign):
            q = list(q)
            pts = V[q]
            nrm = np.cross(pts[1] - pts[0], pts[3] - pts[0]) * sg * dsgn
            if facing(nrm, pv[q].mean(axis=0)):
                walls.append((depth[q].mean(), q, nrm))
        for _, q, nrm in sorted(walls, key=lambda t: t[0]):
            c.create_polygon(*scr[q].flatten(), fill=shade(nrm), outline=EDGE if opaque else "")


        outer = self.caps[0]
        for side, cap in enumerate(self.cap_polys(), start=1):
            pts = V[outer[side]]
            w = np.zeros(3)
            for k in range(len(pts)):
                p, q2 = pts[k], pts[(k + 1) % len(pts)]
                w += np.array([(p[1] - q2[1]) * (p[2] + q2[2]),
                               (p[2] - q2[2]) * (p[0] + q2[0]),
                               (p[0] - q2[0]) * (p[1] + q2[1])])
            nrm = (-w if side == 1 else w) * dsgn
            if facing(nrm, pv[outer[side]].mean(axis=0)):
                c.create_polygon(*scr[cap].flatten(), fill=shade(nrm), outline="")
                if opaque:
                    for cp in self.caps:
                        c.create_polygon(*scr[cp[side]].flatten(), fill="", outline=EDGE, width=1)
        if not opaque:
            for i, j in self.edges:
                c.create_line(*scr[i], *scr[j], fill=EDGE, width=1)
        c.create_text(10, 10, anchor="nw", fill="#666", font=("Arial", 10),
                      text="Каркасная модель • мышь - вращение камеры • F11 - полный экран")

    def draw_proj(self, c, name, iu, iv, P):
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 10:
            return
        s = min(w, h) / 22
        cx, cy = w / 2, h / 2
        c.create_line(6, cy, w - 6, cy, fill="#999", arrow="last")
        c.create_line(cx, h - 6, cx, 6, fill="#999", arrow="last")
        lab = "xyz"
        c.create_text(w - 12, cy - 10, text=lab[iu], fill="#666")
        c.create_text(cx + 10, 12, text=lab[iv], fill="#666")
        hom = np.hstack([self.verts, np.ones((len(self.verts), 1))])
        pr = (P @ hom.T).T
        sc = np.column_stack([cx + pr[:, iu] * s, cy - pr[:, iv] * s])
        EDGE = "#1b3a8a"
        if self.opaque.get():

            dv = np.zeros(3)
            dv[3 - iu - iv] = 1.0
            walls, cap = self.visible_faces(dv)
            for q in walls:
                c.create_polygon(*sc[q].flatten(), fill="#e3e9f6", outline=EDGE, width=2)
            if cap is not None:
                side = cap
                c.create_polygon(*sc[self.cap_polys()[side - 1]].flatten(), fill="#e3e9f6", outline="")
                for cp in self.caps:
                    c.create_polygon(*sc[cp[side]].flatten(), fill="", outline=EDGE, width=2)
        else:
            for i, j in self.edges:
                c.create_line(*sc[i], *sc[j], fill=EDGE, width=2)
        c.create_text(8, 6, anchor="nw", text=f"Проекция на {name}", font=("Arial", 10, "bold"))


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
