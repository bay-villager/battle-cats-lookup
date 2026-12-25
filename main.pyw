import ctypes
import queue
import sys
import threading
import tkinter as tk

from PIL import Image, ImageTk

from cat_data import CatDatabase
from cat_images import download, image_path, read_saved
from tray import create_tray, draw_cat

TITLE = "貓咪大戰爭 數值小工具"

BG = "#fff8e7"
CARD = "#ffffff"
TEXT = "#3b2f2f"
MUTED = "#7d6b5d"
ACCENT = "#c2410c"
BORDER = "#e8d9bd"

FONT = "Microsoft JhengHei UI"

DEFAULT_LEVEL = 30

IMAGE_SIZE = (104, 79)

DOWNLOAD_DELAY = 200

TALENT_WIDTH = 380

LEFT_WIDTH = 375

NAME_WIDTH = 225

STAT_ROWS = [
    ("體力", "hp"), ("攻擊力", "attack"), ("DPS", "dps"),
    ("射程", "range"), ("速度", "speed"), ("擊退", "kb"),
    ("成本", "cost"), ("攻擊頻率", "freq"), ("再生產", "cd"),
]


class App:
    def __init__(self, root):
        self.root = root
        self.db = CatDatabase()
        self.results = []
        self.current = None

        self.scale = root.winfo_fpixels("1i") / 96
        self.photos = {}
        self.downloading = set()
        self.downloaded = queue.Queue()
        self.download_timer = None

        root.title(TITLE)
        root.configure(bg=BG, padx=14, pady=12)
        root.attributes("-topmost", True)
        root.resizable(False, False)

        self.icon_image = ImageTk.PhotoImage(draw_cat())
        root.iconphoto(True, self.icon_image)

        self.left = tk.Frame(root, bg=BG)
        self.left.grid(row=0, column=0, sticky="n")
        tk.Frame(self.left, bg=BG, width=round(LEFT_WIDTH * self.scale), height=1).pack()
        self.right = tk.Frame(root, bg=BG)
        self.right.grid(row=0, column=1, sticky="ns", padx=(12, 0))

        self.build_search()
        self.build_card()
        self.build_talents()
        self.build_tray()
        self.show_message("輸入貓咪名稱，數值就會自動出現")
        self.entry.focus_set()

    def label(self, parent, size=10, color=TEXT, bold=False, **options):
        return tk.Label(
            parent, bg=parent["bg"], fg=color,
            font=(FONT, size, "bold" if bold else "normal"), **options,
        )

    def build_search(self):
        top = tk.Frame(self.left, bg=BG)
        top.pack(fill="x")

        self.label(top, text="貓咪名稱", color=MUTED).grid(row=0, column=0, sticky="w")
        self.label(top, text="等級", color=MUTED).grid(row=0, column=1, sticky="w", padx=(10, 0))

        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *_: self.on_search())
        self.entry = tk.Entry(
            top, textvariable=self.query, font=(FONT, 14), width=22,
            fg=TEXT, relief="solid", bd=1,
        )
        self.entry.grid(row=1, column=0, sticky="we", ipady=3)

        self.level = tk.StringVar(value=str(DEFAULT_LEVEL))
        self.level.trace_add("write", lambda *_: self.show_stats())
        tk.Spinbox(
            top, textvariable=self.level, from_=1, to=130, width=4,
            font=(FONT, 14), fg=TEXT, relief="solid", bd=1,
        ).grid(row=1, column=1, padx=(10, 0), ipady=3)
        top.columnconfigure(0, weight=1)

        box = tk.Frame(self.left, bg=BG)
        box.pack(fill="x", pady=(8, 0))
        scrollbar = tk.Scrollbar(box)
        scrollbar.pack(side="right", fill="y")
        self.listbox = tk.Listbox(
            box, height=5, font=(FONT, 11), fg=TEXT, bg=CARD,
            relief="flat", highlightthickness=1, highlightbackground=BORDER,
            selectbackground=ACCENT, selectforeground="white",
            activestyle="none", exportselection=False,
            yscrollcommand=scrollbar.set,
        )
        self.listbox.pack(side="left", fill="x", expand=True)
        scrollbar.config(command=self.listbox.yview)
        self.listbox.bind("<<ListboxSelect>>", lambda _: self.on_select())

        self.entry.bind("<Down>", lambda _: self.move(1))
        self.entry.bind("<Up>", lambda _: self.move(-1))
        self.entry.bind("<Escape>", lambda _: self.query.set(""))

    def build_card(self):
        card = tk.Frame(
            self.left, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        card.pack(fill="both", pady=(10, 0))

        head = tk.Frame(card, bg=CARD)
        head.pack(fill="x")
        width, height = (round(n * self.scale) for n in IMAGE_SIZE)
        self.blank = ImageTk.PhotoImage(Image.new("RGBA", (width, height)))
        self.picture = self.label(head, size=9, color=MUTED, image=self.blank, compound="center")
        self.picture.pack(side="left", padx=(0, 12))
        names = tk.Frame(head, bg=CARD)
        names.pack(side="left", fill="both", expand=True)

        self.title = self.label(
            names, size=16, bold=True, anchor="w", justify="left",
            wraplength=round(NAME_WIDTH * self.scale),
        )
        self.title.pack(fill="x")
        self.subtitle = self.label(names, color=MUTED, anchor="w")
        self.subtitle.pack(fill="x")

        self.forms = tk.Frame(names, bg=CARD)
        self.forms.pack(fill="x", pady=(6, 0))

        grid = tk.Frame(card, bg=CARD)
        grid.pack(fill="x", pady=8)
        self.values = {}
        for i, (name, key) in enumerate(STAT_ROWS):
            cell = tk.Frame(grid, bg=CARD)
            cell.grid(row=i // 3, column=i % 3, sticky="w", pady=3)
            self.label(cell, size=9, color=MUTED, text=name).pack(anchor="w")
            self.values[key] = self.label(cell, size=14, color=ACCENT, bold=True, text="—")
            self.values[key].pack(anchor="w")
            grid.columnconfigure(i % 3, weight=1, uniform="stat")

        self.detail = self.label(card, anchor="nw", justify="left", wraplength=370)
        self.detail.pack(fill="x")
        self.detail.bind("<Configure>", lambda event: self.detail.config(wraplength=event.width))

        self.label(
            self.left, size=8, color=MUTED, anchor="w",
            text=f"台版 {self.db.version}｜寶物、研究力全滿，不含本能｜成本為第二章",
        ).pack(fill="x", pady=(8, 0))

    def build_talents(self):
        card = tk.Frame(
            self.right, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        card.pack(fill="both", expand=True)

        width = round(TALENT_WIDTH * self.scale)
        tk.Frame(card, bg=CARD, width=width, height=1).pack()

        self.talent_labels = {}
        for key, name in (("normal", "本能"), ("super", "超本能")):
            self.label(card, size=12, color=ACCENT, bold=True, text=name, anchor="w").pack(fill="x")
            label = self.label(card, anchor="nw", justify="left", wraplength=width)
            label.pack(fill="x", pady=(2, 12))
            self.talent_labels[key] = label

        self.label(
            card, size=8, color=MUTED, anchor="w", justify="left", wraplength=width,
            text="「3→30」代表 1 級是 3，最高級是 30。\n本能要第 3 型態以上才能用。",
        ).pack(side="bottom", fill="x")

    def build_tray(self):
        self.tray = create_tray(
            TITLE,
            on_toggle=lambda: self.root.after(0, self.toggle_window),
            on_quit=lambda: self.root.after(0, self.quit),
        )
        self.tray.run_detached()

        self.root.protocol("WM_DELETE_WINDOW", self.root.withdraw)

    def toggle_window(self):
        if self.root.state() == "normal":
            self.root.withdraw()
        else:
            self.root.deiconify()
            self.root.lift()
            self.entry.focus_force()

    def quit(self):
        self.tray.stop()
        self.root.destroy()

    def show_message(self, text):
        self.current = None
        self.title.config(text=text, font=(FONT, 12, "bold"))
        self.subtitle.config(text="")
        self.detail.config(text="")
        self.picture.config(image=self.blank, text="")
        for label in self.talent_labels.values():
            label.config(text="—")
        for value in self.values.values():
            value.config(text="—")
        self.clear_forms()

    def clear_forms(self):
        for button in self.forms.winfo_children():
            button.destroy()

    def on_search(self):
        self.results = self.db.search(self.query.get())
        self.listbox.delete(0, "end")
        for cat_id, form_id in self.results:
            cat = self.db.cats[cat_id]
            rarity = self.db.data["rarities"][cat["rarity"]]
            name = cat["forms"][form_id]["name"]
            self.listbox.insert("end", f" {name}　（{rarity}・第 {form_id + 1} 型態）")

        if self.results:
            self.choose(0)
        elif self.query.get().strip():
            self.show_message("找不到這隻貓，檢查一下有沒有打錯字")
        else:
            self.show_message("輸入貓咪名稱，數值就會自動出現")

    def choose(self, index):
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.see(index)
        self.show_cat(*self.results[index])

    def on_select(self):
        selected = self.listbox.curselection()
        if selected:
            self.show_cat(*self.results[selected[0]])

    def move(self, step):
        if self.results:
            selected = self.listbox.curselection()
            index = selected[0] + step if selected else 0
            self.choose(max(0, min(index, len(self.results) - 1)))
        return "break"

    def show_cat(self, cat_id, form_id):
        self.current = (cat_id, form_id)
        self.clear_forms()
        for i in range(len(self.db.cats[cat_id]["forms"])):
            active = i == form_id
            tk.Button(
                self.forms, text=f"第 {i + 1} 型態", font=(FONT, 9), relief="flat",
                bg=ACCENT if active else BG, fg="white" if active else TEXT,
                command=lambda i=i: self.show_cat(cat_id, i),
            ).pack(side="left", padx=(0, 6))
        self.show_image()
        self.show_stats()

    def image_paths(self, cat_id):
        cat = self.db.cats[cat_id]
        return [image_path(cat_id, i, cat["eggs"]) for i in range(len(cat["forms"]))]

    def get_photo(self, path):
        if path not in self.photos:
            image = read_saved(path)
            if image is None:
                return None
            self.add_photo(path, image)
        return self.photos[path]

    def add_photo(self, path, image):
        size = (self.blank.width(), self.blank.height())
        self.photos[path] = ImageTk.PhotoImage(image.resize(size, Image.Resampling.LANCZOS))

    def show_image(self):
        if self.download_timer:
            self.root.after_cancel(self.download_timer)
            self.download_timer = None

        cat_id, form_id = self.current
        paths = self.image_paths(cat_id)
        photo = self.get_photo(paths[form_id])
        if photo:
            self.picture.config(image=photo, text="")
        else:
            self.picture.config(image=self.blank, text="圖片下載中…")

        paths.insert(0, paths.pop(form_id))
        missing = [path for path in paths if self.get_photo(path) is None]
        if missing:
            self.download_timer = self.root.after(DOWNLOAD_DELAY, self.start_download, missing)

    def start_download(self, paths):
        self.download_timer = None
        paths = [path for path in paths if path not in self.downloading]
        if not paths:
            return
        if not self.downloading:
            self.root.after(100, self.check_downloads)
        self.downloading.update(paths)

        def work():
            for path in paths:
                self.downloaded.put((path, download(path)))

        threading.Thread(target=work, daemon=True).start()

    def check_downloads(self):
        while not self.downloaded.empty():
            path, image = self.downloaded.get()
            self.downloading.discard(path)
            if image:
                self.add_photo(path, image)
            if self.current is None:
                continue
            cat_id, form_id = self.current
            if self.image_paths(cat_id)[form_id] == path:
                if image:
                    self.picture.config(image=self.photos[path], text="")
                else:
                    self.picture.config(image=self.blank, text="沒有圖片\n請檢查網路")
        if self.downloading:
            self.root.after(100, self.check_downloads)

    def show_stats(self):
        if self.current is None:
            return
        if not self.level.get().isdecimal():
            return

        stats = self.db.stats(*self.current, int(self.level.get()))
        self.title.config(text=stats["name"], font=(FONT, 16, "bold"))
        self.subtitle.config(
            text=f"{stats['rarity']}・No.{stats['id'] + 1}・Lv {stats['level']}（上限 {stats['max_level']}）"
        )
        for key, label in self.values.items():
            value = stats[key]
            label.config(text=f"{value:,}" if isinstance(value, int) else value)

        lines = ["攻擊方式：" + stats["attack_type"]]
        if len(stats["hits"]) > 1:
            lines.append("連續攻擊：" + " + ".join(f"{hit:,}" for hit in stats["hits"]))
        lines.append("屬性：" + ("、".join(stats["traits"]) or "沒有"))
        lines.append("無效：" + ("、".join(stats["immunes"]) or "沒有"))
        if stats["abilities"]:
            lines += ["能力：" + ability for ability in stats["abilities"]]
        else:
            lines.append("能力：沒有")
        self.detail.config(text=self.bullets(lines))

        talents = stats["talents"]
        normal = list(talents["normal"])
        if talents["traits"]:
            normal.insert(0, "附加屬性：" + "、".join(talents["traits"]))
        self.talent_labels["normal"].config(text=self.bullets(normal) or "沒有本能")
        self.talent_labels["super"].config(text=self.bullets(talents["super"]) or "沒有超本能")

    @staticmethod
    def bullets(lines):
        return "\n".join("• " + line for line in lines).replace(" ", "\u00a0")


def show_running_window():
    user32 = ctypes.windll.user32
    window = user32.FindWindowW("TkTopLevel", TITLE)
    if window:
        user32.ShowWindow(window, 9)
        user32.SetForegroundWindow(window)
    return bool(window)


def main():
    if show_running_window():
        return

    ctypes.windll.shcore.SetProcessDpiAwareness(1)

    root = tk.Tk()
    App(root)
    if "--tray" in sys.argv:
        root.withdraw()
    root.mainloop()


if __name__ == "__main__":
    main()
