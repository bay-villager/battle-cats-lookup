import ctypes
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageOps, ImageTk

from cat_data import CatDatabase
from cat_images import download, enemy_image_path, image_path, read_saved
from enemy_data import EnemyDatabase
from stage_data import StageDatabase
from tray import create_tray, draw_cat

TITLE = "貓咪大戰爭 數值小工具"

BG = "#fff8e7"
CARD = "#ffffff"
TEXT = "#3b2f2f"
MUTED = "#7d6b5d"
ACCENT = "#c2410c"
BORDER = "#e8d9bd"

FONT = "Microsoft JhengHei UI"

IMAGE_SIZE = (104, 79)

DOWNLOAD_DELAY = 200

SIDE_WIDTH = 380

LEFT_WIDTH = 375

NAME_WIDTH = 225

STAT_ROWS = [
    ("體力", "hp"), ("攻擊力", "attack"), ("DPS", "dps"),
    ("射程", "range"), ("速度", "speed"), ("擊退", "kb"),
    ("成本", "cost"), ("攻擊頻率", "freq"), ("再生產", "cd"),
]

ENEMY_ROWS = [
    ("體力", "hp"), ("攻擊力", "attack"), ("DPS", "dps"),
    ("射程", "range"), ("速度", "speed"), ("擊退", "kb"),
    ("掉落金錢", "money"), ("攻擊頻率", "freq"), ("攻擊前搖", "windup"),
]

STAGE_ROWS = [
    ("敵城體力", "hp"), ("統率力", "energy"), ("經驗值", "xp"),
    ("戰線長度", "len"), ("敵人上限", "max"), ("難易度", "diff"),
    ("敵人種類", "kinds"), ("星級倍率", "crown"), ("接關", "continue"),
]

LINE_COLUMNS = [
    ("倍率", "percent", 140), ("數量", "count", 45), ("城堡體力", "castle", 123),
    ("出現時間", "start", 122), ("再出現", "wait", 123),
]

LINE_NAME_WIDTH = 215
THUMB_SIZE = (36, 28)
LINE_HEIGHT = 32

MODES = {
    "cat": {
        "tab": "貓咪圖鑑",
        "name": "貓咪名稱",
        "level": "等級",
        "default": "30",
        "spin": {"from_": 1, "to": 130, "increment": 1},
        "rows": STAT_ROWS,
        "sections": ("本能", "超本能"),
        "hint": "輸入貓咪名稱，數值就會自動出現",
        "missing": "找不到這隻貓，檢查一下有沒有打錯字",
        "note": "「3→30」代表 1 級是 3，最高級是 30。\n本能要第 3 型態以上才能用。",
        "footer": "寶物、研究力全滿，不含本能｜成本為第二章",
    },
    "enemy": {
        "tab": "敵人圖鑑",
        "name": "敵人名稱",
        "level": "倍率 %",
        "default": "100",
        "spin": {"from_": 100, "to": 99999, "increment": 100},
        "rows": ENEMY_ROWS,
        "sections": ("能力", "介紹"),
        "hint": "輸入敵人名稱，或直接點上面的清單",
        "missing": "找不到這個敵人，檢查一下有沒有打錯字",
        "note": "關卡裡的敵人會變強，把關卡的倍率填到「倍率 %」就能看到變強後的數值。",
        "footer": "寶物、研究力全滿",
    },
    "stage": {
        "tab": "關卡圖鑑",
        "name": "關卡名稱或地圖名稱",
        "level": "",
        "default": "1",
        "spin": {"from_": 1, "to": 4, "increment": 1},
        "rows": STAGE_ROWS,
        "sections": ("", ""),
        "hint": "點上面的地圖，或輸入關卡、地圖名稱",
        "missing": "找不到這個關卡，檢查一下有沒有打錯字",
        "note": "點兩下敵人，可以看他在這一關的數值。\n"
                "倍率寫成「300%／200%」時，前面是體力，後面是攻擊力。\n"
                "「城堡體力 99%」代表敵城剩下 99% 以下才會出現；「傷害」是對敵城造成的傷害。\n"
                "「達標」是城堡體力或傷害到了的時候；「貓倒 30 隻」是貓咪要倒下 30 隻才會出現。",
        "footer": "經驗值是寶物全滿的數字",
    },
}


class App:
    def __init__(self, root):
        self.root = root
        self.cat_db = CatDatabase()
        self.enemy_db = EnemyDatabase()
        self.stage_db = StageDatabase(self.enemy_db.enemies)
        self.dbs = {"cat": self.cat_db, "enemy": self.enemy_db, "stage": self.stage_db}
        self.mode = "cat"
        self.levels = {mode: info["default"] for mode, info in MODES.items()}
        self.results = []
        self.current = None
        self.back = None
        self.attack_percent = None

        self.scale = root.winfo_fpixels("1i") / 96
        self.photos = {}
        self.thumbs = {}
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

        self.build_tabs()
        self.build_search()
        self.build_card()
        self.build_side()
        self.build_lines()
        self.build_tray()
        self.set_mode("cat")
        self.entry.focus_set()

    def label(self, parent, size=10, color=TEXT, bold=False, **options):
        return tk.Label(
            parent, bg=parent["bg"], fg=color,
            font=(FONT, size, "bold" if bold else "normal"), **options,
        )

    def build_tabs(self):
        bar = tk.Frame(self.left, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        self.tabs = {}
        for mode, info in MODES.items():
            button = tk.Button(
                bar, text=info["tab"], font=(FONT, 11, "bold"), relief="flat",
                command=lambda mode=mode: self.set_mode(mode),
            )
            button.pack(side="left", fill="x", expand=True)
            self.tabs[mode] = button

    def set_mode(self, mode):
        self.levels[self.mode] = self.level.get()
        self.current = None
        self.back = None
        self.mode = mode
        info = MODES[mode]

        for name, button in self.tabs.items():
            active = name == mode
            button.config(bg=ACCENT if active else CARD, fg="white" if active else TEXT)
        self.name_label.config(text=info["name"])
        self.level_label.config(text=info["level"])
        self.level_box.config(**info["spin"])
        self.level.set(self.levels[mode])
        for (name_label, _), (name, _) in zip(self.cells, info["rows"]):
            name_label.config(text=name)
        for (title, _), name in zip(self.sections, info["sections"]):
            title.config(text=name)
        self.note.config(text=info["note"])

        stage = mode == "stage"
        for widget in (self.level_label, self.level_box):
            widget.grid_remove() if stage else widget.grid()
        (self.side if stage else self.line_card).pack_forget()
        (self.line_card if stage else self.side).pack(fill="both", expand=True)
        self.subtitle.config(wraplength=round(NAME_WIDTH * self.scale) if stage else 0)
        self.footer.config(text=f"台版 {self.cat_db.version}｜{info['footer']}")

        self.query.set("")
        self.entry.focus_set()

    def build_search(self):
        top = tk.Frame(self.left, bg=BG)
        top.pack(fill="x")

        self.name_label = self.label(top, color=MUTED)
        self.name_label.grid(row=0, column=0, sticky="w")
        self.level_label = self.label(top, color=MUTED)
        self.level_label.grid(row=0, column=1, sticky="w", padx=(10, 0))

        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *_: self.on_search())
        self.entry = tk.Entry(
            top, textvariable=self.query, font=(FONT, 14), width=22,
            fg=TEXT, relief="solid", bd=1,
        )
        self.entry.grid(row=1, column=0, sticky="we", ipady=3)

        self.level = tk.StringVar(value=self.levels["cat"])
        self.level.trace_add("write", lambda *_: self.show_stats())
        self.level_box = tk.Spinbox(
            top, textvariable=self.level, width=5,
            font=(FONT, 14), fg=TEXT, relief="solid", bd=1,
        )
        self.level_box.grid(row=1, column=1, padx=(10, 0), ipady=3)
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
        self.subtitle = self.label(names, color=MUTED, anchor="w", justify="left")
        self.subtitle.pack(fill="x")

        self.forms = tk.Frame(names, bg=CARD)
        self.forms.pack(fill="x", pady=(6, 0))

        grid = tk.Frame(card, bg=CARD)
        grid.pack(fill="x", pady=8)
        self.cells = []
        for i in range(len(STAT_ROWS)):
            cell = tk.Frame(grid, bg=CARD)
            cell.grid(row=i // 3, column=i % 3, sticky="w", pady=3)
            name_label = self.label(cell, size=9, color=MUTED)
            name_label.pack(anchor="w")
            value_label = self.label(cell, size=14, color=ACCENT, bold=True, text="—")
            value_label.pack(anchor="w")
            self.cells.append((name_label, value_label))
            grid.columnconfigure(i % 3, weight=1, uniform="stat")

        self.detail = self.label(card, anchor="nw", justify="left", wraplength=370)
        self.detail.pack(fill="x")
        self.detail.bind("<Configure>", lambda event: self.detail.config(wraplength=event.width))

        self.footer = self.label(self.left, size=8, color=MUTED, anchor="w")
        self.footer.pack(fill="x", pady=(8, 0))

    def build_side(self):
        card = tk.Frame(
            self.right, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.side = card

        width = round(SIDE_WIDTH * self.scale)
        tk.Frame(card, bg=CARD, width=width, height=1).pack()

        self.sections = []
        for _ in range(2):
            title = self.label(card, size=12, color=ACCENT, bold=True, anchor="w")
            title.pack(fill="x")
            label = self.label(card, anchor="nw", justify="left", wraplength=width)
            label.pack(fill="x", pady=(2, 12))
            self.sections.append((title, label))

        self.note = self.label(card, size=8, color=MUTED, anchor="w", justify="left", wraplength=width)
        self.note.pack(side="bottom", fill="x")

    def build_lines(self):
        card = tk.Frame(
            self.right, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.line_card = card
        self.label(card, size=12, color=ACCENT, bold=True, anchor="w", text="出場敵人").pack(fill="x")

        def big(size):
            return round(size * self.scale)

        style = ttk.Style()
        style.configure("Lines.Treeview", font=(FONT, 10), rowheight=big(LINE_HEIGHT), foreground=TEXT)
        style.configure("Lines.Treeview.Heading", font=(FONT, 9), foreground=MUTED)

        width = big(LINE_NAME_WIDTH + sum(column[2] for column in LINE_COLUMNS))
        note = self.label(
            card, size=8, color=MUTED, anchor="w", justify="left",
            wraplength=width, text=MODES["stage"]["note"],
        )
        note.pack(side="bottom", fill="x", pady=(8, 0))

        box = tk.Frame(card, bg=CARD)
        box.pack(fill="both", expand=True, pady=(6, 0))
        scrollbar = tk.Scrollbar(box)
        scrollbar.pack(side="right", fill="y")
        self.lines = ttk.Treeview(
            box, style="Lines.Treeview", height=8, selectmode="browse",
            columns=[column[1] for column in LINE_COLUMNS], yscrollcommand=scrollbar.set,
        )
        self.lines.heading("#0", text="敵人", anchor="w")
        self.lines.column("#0", width=big(LINE_NAME_WIDTH), stretch=False)
        for title, key, size in LINE_COLUMNS:
            self.lines.heading(key, text=title, anchor="w")
            self.lines.column(key, width=big(size), stretch=False)
        self.lines.tag_configure("boss", foreground=ACCENT)
        self.lines.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.lines.yview)
        self.lines.bind("<Double-1>", lambda event: self.open_enemy(self.lines.identify_row(event.y)))
        self.lines.bind("<Return>", lambda _: self.open_enemy(self.lines.focus()))
        self.line_data = []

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
        for _, label in self.sections + self.cells:
            label.config(text="—")
        self.clear_forms()
        self.fill_lines([])
        self.fit_window()

    def fit_window(self):
        self.root.geometry("")

    def clear_forms(self):
        for button in self.forms.winfo_children():
            button.destroy()

    def on_search(self):
        self.results = self.dbs[self.mode].search(self.query.get())
        self.listbox.delete(0, "end")
        self.listbox.insert("end", *(self.result_text(*place) for place in self.results))

        if not self.query.get().strip():
            self.show_message(MODES[self.mode]["hint"])
        elif self.results:
            self.choose(0)
        else:
            self.show_message(MODES[self.mode]["missing"])

    def result_text(self, number, form_id=None):
        if self.mode == "stage":
            return " " + self.stage_db.result_text(number, form_id)
        if self.mode == "enemy":
            enemy = self.enemy_db.enemies[number]
            traits = "、".join(self.enemy_db.traits(enemy))
            return f" {enemy['name']}　（{traits or '沒有屬性'}）"
        cat = self.cat_db.cats[number]
        rarity = self.cat_db.data["rarities"][cat["rarity"]]
        return f" {cat['forms'][form_id]['name']}　（{rarity}・第 {form_id + 1} 型態）"

    def show(self, place):
        if self.mode == "cat":
            self.show_cat(*place)
        elif self.mode == "enemy":
            self.show_enemy(*place)
        else:
            self.show_stage(*place)

    def choose(self, index):
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.see(index)
        self.show(self.results[index])

    def on_select(self):
        selected = self.listbox.curselection()
        if selected:
            self.show(self.results[selected[0]])

    def move(self, step):
        if self.results:
            selected = self.listbox.curselection()
            index = selected[0] + step if selected else 0
            self.choose(max(0, min(index, len(self.results) - 1)))
        return "break"

    def show_cat(self, cat_id, form_id):
        self.current = (cat_id, form_id)
        self.clear_forms()
        for i in range(len(self.cat_db.cats[cat_id]["forms"])):
            active = i == form_id
            self.form_button(f"第 {i + 1} 型態", active, lambda i=i: self.show_cat(cat_id, i))
        self.show_image()
        self.show_stats()

    def form_button(self, text, active, command):
        tk.Button(
            self.forms, text=text, font=(FONT, 9), relief="flat", command=command,
            bg=ACCENT if active else BG, fg="white" if active else TEXT,
        ).pack(side="left", padx=(0, 6))

    def show_enemy(self, enemy_id):
        self.current = (enemy_id,)
        self.clear_forms()
        if self.back:
            self.form_button("← 回到關卡", False, self.back_to_stage)
        self.show_image()
        self.show_stats()

    def show_stage(self, index, map_number=None):
        if index is None:
            self.query.set(self.stage_db.name_of_map(map_number))
            self.choose(self.results.index((self.stage_db.map_starts[map_number],)))
            return
        self.current = (index,)
        self.show_image()
        self.show_stats()

    def show_stage_stats(self):
        index, = self.current
        stats = self.stage_db.stats(index, int(self.level.get()))
        self.clear_forms()
        if len(stats["stars"]) > 1:
            for i, (text, _) in enumerate(stats["stars"], 1):
                self.form_button(text, i == stats["star"], lambda i=i: self.level.set(str(i)))

        self.title.config(text=stats["name"], font=(FONT, 16, "bold"))
        self.subtitle.config(text=f"{stats['group']}・{stats['map']}")
        self.fill_cells(stats)
        lines = ["獎勵：" + ("、".join(stats["rewards"]) or "沒有")]
        lines.append("出擊限制：" + ("；".join(stats["limits"]) or "沒有"))
        text = self.bullets(lines + stats["notes"]).replace("）、", "）、 ")
        self.detail.config(text=text)
        self.fill_lines(stats["lines"])

    def fill_lines(self, lines):
        self.lines.delete(*self.lines.get_children())
        self.line_data = lines
        for i, line in enumerate(lines):
            self.lines.insert(
                "", "end", iid=str(i), text=" " + line["name"],
                values=[line[column[1]] for column in LINE_COLUMNS],
                tags=("boss",) if line["boss"] or line["base"] else (),
            )
        self.fill_thumbs()

    def fill_thumbs(self):
        for i, line in enumerate(self.line_data):
            thumb = self.thumbs.get(enemy_image_path(line["enemy"]))
            if thumb:
                self.lines.item(str(i), image=thumb)

    def open_enemy(self, row):
        if not row:
            return
        line = self.line_data[int(row)]
        back = (self.query.get(), self.current)
        self.set_mode("enemy")
        self.back = back
        self.attack_percent = (line["enemy"], line["hp"], line["attack"])
        self.level.set(str(line["hp"]))
        self.choose(line["enemy"])

    def back_to_stage(self):
        query, place = self.back
        self.set_mode("stage")
        self.query.set(query)
        self.choose(self.results.index(place))

    def image_paths(self):
        if self.mode == "enemy":
            return [enemy_image_path(*self.current)]
        if self.mode == "stage":
            lines = self.stage_db.enemy_order(*self.current)
            return [enemy_image_path(enemy) for enemy in lines]
        cat_id, form_id = self.current
        cat = self.cat_db.cats[cat_id]
        paths = [image_path(cat_id, i, cat["eggs"]) for i in range(len(cat["forms"]))]
        paths.insert(0, paths.pop(form_id))
        return paths

    def get_photo(self, path):
        if path not in self.photos:
            image = read_saved(path)
            if image is None:
                return None
            self.add_photo(path, image)
        return self.photos[path]

    def add_photo(self, path, image):
        size = (self.blank.width(), self.blank.height())
        self.photos[path] = ImageTk.PhotoImage(ImageOps.pad(image, size, Image.Resampling.LANCZOS))
        if path.startswith("e/"):
            size = tuple(round(n * self.scale) for n in THUMB_SIZE)
            self.thumbs[path] = ImageTk.PhotoImage(ImageOps.pad(image, size, Image.Resampling.LANCZOS))

    def show_image(self):
        if self.download_timer:
            self.root.after_cancel(self.download_timer)
            self.download_timer = None

        paths = self.image_paths()
        photo = self.get_photo(paths[0])
        if photo:
            self.picture.config(image=photo, text="")
        else:
            self.picture.config(image=self.blank, text="圖片下載中…")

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
            if self.image_paths()[0] == path:
                if image:
                    self.picture.config(image=self.photos[path], text="")
                else:
                    self.picture.config(image=self.blank, text="沒有圖片\n請檢查網路")
        if self.mode == "stage":
            self.fill_thumbs()
        if self.downloading:
            self.root.after(100, self.check_downloads)

    def show_stats(self):
        if self.current is None:
            return
        if not self.level.get().isdecimal():
            return
        if self.mode == "stage":
            self.show_stage_stats()
            return

        level = int(self.level.get())
        if self.mode == "cat":
            stats = self.cat_db.stats(*self.current, level)
            subtitle = f"{stats['rarity']}・No.{stats['id'] + 1}・Lv {stats['level']}（上限 {stats['max_level']}）"
        else:
            attack = None
            if self.attack_percent and self.attack_percent[:2] == (*self.current, level):
                attack = self.attack_percent[2]
            stats = self.enemy_db.stats(*self.current, level, attack)
            subtitle = f"No.{stats['id'] + 1}・倍率 {stats['percent']:,}%"
            if stats["attack_percent"] != stats["percent"]:
                subtitle += f"\n攻擊力倍率 {stats['attack_percent']:,}%"
        self.title.config(text=stats["name"], font=(FONT, 16, "bold"))
        self.subtitle.config(text=subtitle)
        self.fill_cells(stats)

        lines = ["攻擊方式：" + stats["attack_type"]]
        if len(stats["hits"]) > 1:
            lines.append("連續攻擊：" + " + ".join(f"{hit:,}" for hit in stats["hits"]))
        lines.append("屬性：" + ("、".join(stats["traits"]) or "沒有"))
        lines.append("無效：" + ("、".join(stats["immunes"]) or "沒有"))
        if self.mode == "cat":
            lines += ["能力：" + ability for ability in stats["abilities"] or ["沒有"]]
            side = self.talent_texts(stats["talents"])
        else:
            side = (self.bullets(stats["abilities"]) or "沒有特殊能力", stats["desc"] or "沒有介紹")
        self.detail.config(text=self.bullets(lines))
        for (_, label), text in zip(self.sections, side):
            label.config(text=text)

    def fill_cells(self, stats):
        self.fit_window()
        for (_, label), (_, key) in zip(self.cells, MODES[self.mode]["rows"]):
            value = stats[key]
            text = f"{value:,}" if isinstance(value, int) else value
            size = 10 if len(text.encode()) > 18 else 14
            label.config(text=text, font=(FONT, size, "bold"))

    def talent_texts(self, talents):
        normal = list(talents["normal"])
        if talents["traits"]:
            normal.insert(0, "附加屬性：" + "、".join(talents["traits"]))
        return (
            self.bullets(normal) or "沒有本能",
            self.bullets(talents["super"]) or "沒有超本能",
        )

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
