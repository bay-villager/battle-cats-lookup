import ctypes
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from account import AccountError, Accounts, make_code, read_code
from advise import Advisor
from cat_data import CatDatabase
from cat_images import download, enemy_image_path, image_path, read_saved
from enemy_data import EnemyDatabase
from gacha_data import GachaDatabase
from rank_data import CAT_STATS, ENEMY_STATS, Ranking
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

ADVICE_NAME_WIDTH = 270
ADVICE_COLUMNS = [
    ("工作", "role", 60), ("等級", "level", 60), ("推薦的原因", "why", 378),
]

MINE_NAME_WIDTH = 330
MINE_COLUMNS = [("稀有度", "rarity", 110), ("型態", "form", 100), ("等級", "level", 80)]
MINE_HEIGHT = 13

RANK_WIDTH = 105
RANK_COLUMNS = [
    ("名稱", "name", 240), ("數值", "text", 128), ("說明", "info", 295),
]

IMAGE_BATCH = 10

ALL = "全部"

MODES = {
    "cat": {
        "tab": "貓咪圖鑑",
        "name": "貓咪名稱",
        "level": "等級",
        "default": "30",
        "spin": {"from_": 1, "to": 130, "increment": 1},
        "rows": STAT_ROWS,
        "sections": ("本能", "超本能", "抽到的機率"),
        "hint": "輸入貓咪名稱，數值就會自動出現",
        "missing": "找不到這隻貓，檢查一下有沒有打錯字",
        "note": "「3→30」代表 1 級是 3，最高級是 30。\n本能要第 3 型態以上才能用。\n"
                "機率是那個轉蛋開放時，抽一次會中的機會；內容常常會換，以遊戲裡寫的為準。",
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
    "rank": {
        "tab": "排行榜",
        "default": "30",
        "footer": "寶物、研究力全滿，不含本能",
    },
    "mine": {
        "tab": "我的貓咪",
        "default": "30",
        "footer": "帳號和貓咪只存在這台電腦",
    },
}


class App:
    def __init__(self, root):
        self.root = root
        self.cat_db = CatDatabase()
        self.enemy_db = EnemyDatabase()
        self.stage_db = StageDatabase(self.enemy_db.enemies)
        self.ranking = Ranking(self.cat_db, self.enemy_db, self.stage_db)
        self.gacha = GachaDatabase()
        self.advisor = Advisor(self.cat_db, self.enemy_db, self.stage_db)
        self.accounts = Accounts(self.cat_db.cats)
        self.dbs = {"cat": self.cat_db, "enemy": self.enemy_db, "stage": self.stage_db}
        self.mode = "cat"
        self.levels = {mode: info["default"] for mode, info in MODES.items()}
        self.results = []
        self.current = None
        self.image_timer = None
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
        self.body = tk.Frame(self.left, bg=BG)

        self.build_tabs()
        self.body.pack(fill="x")
        self.build_search()
        self.build_card()
        self.build_side()
        self.build_lines()
        self.build_rank()
        self.build_mine()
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
        self.mode = mode
        self.back_button.pack_forget()
        self.stop_images()
        info = MODES[mode]

        for name, button in self.tabs.items():
            active = name == mode
            button.config(bg=ACCENT if active else CARD, fg="white" if active else TEXT)
        self.footer.config(text=f"台版 {self.cat_db.version}｜{info['footer']}")

        bodies = {"rank": self.rank_body, "mine": self.mine_body}
        cards = {"stage": self.line_card, "rank": self.rank_card, "mine": self.mine_card}
        for frame in (self.body, *bodies.values(), self.side, *cards.values()):
            frame.pack_forget()
        bodies.get(mode, self.body).pack(fill="x", before=self.footer)
        cards.get(mode, self.side).pack(fill="both", expand=True)
        if mode == "rank":
            self.show_rank()
            self.ranks.focus_set()
            return
        if mode == "mine":
            self.show_mine()
            return

        self.name_label.config(text=info["name"])
        self.level_label.config(text=info["level"])
        self.level_box.config(**info["spin"])
        self.level.set(self.levels[mode])
        for (name_label, _), (name, _) in zip(self.cells, info["rows"]):
            name_label.config(text=name)
        for (title, _), name in zip(self.sections, info["sections"]):
            title.config(text=name)
        for widget in self.sections[2]:
            widget.pack_forget()
        if mode == "cat":
            title, label = self.sections[2]
            title.pack(fill="x")
            label.pack(fill="x", pady=(2, 12))
        self.note.config(text=info["note"])

        stage = mode == "stage"
        for widget in (self.level_label, self.level_box):
            widget.grid_remove() if stage else widget.grid()
        self.subtitle.config(wraplength=round(NAME_WIDTH * self.scale) if stage else 0)

        self.query.set("")
        self.entry.focus_set()

    def build_search(self):
        top = tk.Frame(self.body, bg=BG)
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

        box = tk.Frame(self.body, bg=BG)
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
            self.body, bg=CARD, padx=14, pady=10,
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
        self.back_button = tk.Button(names, font=(FONT, 9), relief="flat", bg=BG, fg=TEXT)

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
        for _ in range(3):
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
        head = tk.Frame(card, bg=CARD)
        head.pack(fill="x")
        self.stage_view = "lines"
        self.view_buttons = {}
        for view, text in (("lines", "出場敵人"), ("advice", "這關適合的角色")):
            button = tk.Button(
                head, text=text, font=(FONT, 11, "bold"), relief="flat", padx=12,
                command=lambda view=view: self.show_view(view),
            )
            button.pack(side="left", padx=(0, 6))
            self.view_buttons[view] = button

        def big(size):
            return round(size * self.scale)

        style = ttk.Style()
        style.configure("Lines.Treeview", font=(FONT, 10), rowheight=big(LINE_HEIGHT), foreground=TEXT)
        style.configure("Lines.Treeview.Heading", font=(FONT, 9), foreground=MUTED)
        self.root.option_add("*TCombobox*Listbox.font", (FONT, 10))

        width = big(LINE_NAME_WIDTH + sum(column[2] for column in LINE_COLUMNS))
        self.line_view = tk.Frame(card, bg=CARD)
        note = self.label(
            self.line_view, size=8, color=MUTED, anchor="w", justify="left",
            wraplength=width, text=MODES["stage"]["note"],
        )
        note.pack(side="bottom", fill="x", pady=(8, 0))

        self.lines = self.build_table(
            self.line_view, "敵人", LINE_NAME_WIDTH, LINE_COLUMNS, self.open_enemy,
        )
        self.build_advice(card, width)
        self.show_view("lines")
        self.line_data = []

    def build_advice(self, card, width):
        self.advice_view = tk.Frame(card, bg=CARD)
        self.only_mine = tk.BooleanVar(value=True)
        self.mine_check = tk.Checkbutton(
            self.advice_view, text="只從我有的貓咪裡面挑", variable=self.only_mine,
            font=(FONT, 10), bg=CARD, fg=TEXT, activebackground=CARD, command=self.show_advice,
        )
        self.mine_check.pack(anchor="w", pady=(6, 0))
        note = self.label(
            self.advice_view, size=8, color=MUTED, anchor="w", justify="left", wraplength=width,
            text="點一下角色看完整的原因，點兩下看他的數值。\n"
                 "這是用屬性、能力、射程、傷害算出來的建議，沒有真的打過，不保證一定會贏。",
        )
        note.pack(side="bottom", fill="x", pady=(8, 0))
        self.advice_text = self.label(
            self.advice_view, anchor="nw", justify="left", wraplength=width, height=3,
        )
        self.advice_text.pack(side="bottom", fill="x", pady=(8, 0))
        self.advice = self.build_table(
            self.advice_view, "角色", ADVICE_NAME_WIDTH, ADVICE_COLUMNS, self.open_advice, height=10,
        )
        self.advice.bind("<<TreeviewSelect>>", lambda _: self.show_reason())
        self.advice_rows = []

    def show_view(self, view):
        self.stage_view = view
        for name, button in self.view_buttons.items():
            active = name == view
            button.config(bg=ACCENT if active else BG, fg="white" if active else TEXT)
        self.line_view.pack_forget()
        self.advice_view.pack_forget()
        (self.line_view if view == "lines" else self.advice_view).pack(fill="both", expand=True)
        self.show_advice()

    def show_advice(self):
        if self.mode != "stage" or self.stage_view != "advice":
            return
        self.advice.delete(*self.advice.get_children())
        self.advice_rows = []
        login = self.accounts.name is not None
        self.mine_check.config(
            state="normal" if login else "disabled",
            text="只從我有的貓咪裡面挑" if login else "只從我有的貓咪裡面挑（要先到「我的貓咪」登入）",
        )
        if self.current is None:
            self.advice_text.config(text="先選一個關卡")
            return
        owned = self.accounts.cats if login and self.only_mine.get() else None
        if owned == {}:
            self.advice_text.config(text="你還沒有輸入貓咪，先到「我的貓咪」一格一格填好")
            return

        for team in self.advisor.recommend(*self.current, int(self.level.get()), owned):
            self.advice_rows += [cat | {"role": team["role"]} for cat in team["cats"]]
        for i, row in enumerate(self.advice_rows):
            self.advice.insert(
                "", "end", iid=str(i), text=" " + row["name"],
                values=[row["role"], row["level"], "；".join(row["reasons"])],
            )
        if self.advice_rows:
            self.advice.selection_set("0")
        else:
            self.advice_text.config(text="這一關的出擊限制太嚴格，你沒有可以用的貓咪")
        self.fill_advice_images(True)

    def fill_advice_images(self, start=False):
        missing = []
        for i, row in enumerate(self.advice_rows):
            path = self.rank_path(row)
            if self.get_photo(path):
                self.advice.item(str(i), image=self.thumbs[path])
            else:
                missing.append(path)
        if start and missing:
            self.start_download(missing)

    def show_reason(self):
        selected = self.advice.selection()
        if selected:
            row = self.advice_rows[int(selected[0])]
            self.advice_text.config(text=f"{row['role']}・{row['name']}：" + "；".join(row["reasons"]))

    def open_advice(self, row):
        if not row:
            return
        cat = self.advice_rows[int(row)]
        query, place = self.query.get(), self.current
        star = self.level.get()
        self.open_cat(cat["place"], cat["level"])
        self.show_back("← 回到關卡", lambda: self.back_to_stage(query, place, star))

    def open_cat(self, place, level):
        self.set_mode("cat")
        self.level.set(str(level))
        self.query.set(self.cat_db.cats[place[0]]["forms"][place[1]]["name"])
        self.choose(self.results.index(place))

    def build_table(self, card, title, width, columns, on_open, height=8):
        box = tk.Frame(card, bg=CARD)
        box.pack(fill="both", expand=True, pady=(6, 0))
        scrollbar = tk.Scrollbar(box)
        scrollbar.pack(side="right", fill="y")
        table = ttk.Treeview(
            box, style="Lines.Treeview", height=height, selectmode="browse",
            columns=[column[1] for column in columns], yscrollcommand=scrollbar.set,
        )
        table.heading("#0", text=title, anchor="w")
        table.column("#0", width=round(width * self.scale), stretch=False)
        for title, key, size in columns:
            table.heading(key, text=title, anchor="w")
            table.column(key, width=round(size * self.scale), stretch=False)
        table.tag_configure("boss", foreground=ACCENT)
        table.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=table.yview)
        table.bind("<Double-1>", lambda event: on_open(table.identify_row(event.y)))
        table.bind("<Return>", lambda _: on_open(table.focus()))
        return table

    def build_rank(self):
        self.rank_body = tk.Frame(self.left, bg=BG)
        self.rank_who = "cat"
        self.rank_choice = {"cat": ("hp", True), "enemy": ("hp", True)}
        self.rank_rows = []

        def section(text):
            self.label(self.rank_body, color=MUTED, text=text).pack(anchor="w", pady=(8, 2))
            frame = tk.Frame(self.rank_body, bg=BG)
            frame.pack(fill="x")
            return frame

        def buttons(frame, texts, command, columns):
            result = []
            for i, text in enumerate(texts):
                button = tk.Button(
                    frame, text=text, font=(FONT, 11), relief="flat",
                    command=lambda i=i: command(i),
                )
                button.grid(row=i // columns, column=i % columns, sticky="we", padx=2, pady=2)
                frame.columnconfigure(i % columns, weight=1, uniform="rank")
                result.append(button)
            return result

        self.who_buttons = buttons(section("排誰"), ["貓咪", "敵人"], self.choose_who, 2)
        self.stat_buttons = buttons(section("比什麼"), [""] * len(CAT_STATS), self.choose_stat, 3)
        self.order_buttons = buttons(
            section("順序"), ["從大到小", "從小到大"], lambda i: self.choose_order(i == 0), 2,
        )

        self.filters = section("篩選")
        self.filters.columnconfigure(1, weight=1)
        self.rank_trait = tk.StringVar(value=ALL)
        self.rank_rarity = tk.StringVar(value=ALL)
        self.rank_level = tk.StringVar(value=MODES["rank"]["default"])
        self.trait_box = ttk.Combobox(self.filters, textvariable=self.rank_trait)
        self.rarity_box = ttk.Combobox(
            self.filters, textvariable=self.rank_rarity,
            values=[ALL] + self.cat_db.data["rarities"],
        )
        level_box = tk.Spinbox(
            self.filters, textvariable=self.rank_level, from_=1, to=130, width=5,
            font=(FONT, 11), fg=TEXT, relief="solid", bd=1,
        )
        for box in (self.trait_box, self.rarity_box):
            box.config(state="readonly", font=(FONT, 11))
            box.bind("<<ComboboxSelected>>", lambda _: self.show_rank())
        self.rank_level.trace_add("write", lambda *_: self.show_rank())

        self.cat_filters = []
        for row, (text, widget) in enumerate(
            [("屬性", self.trait_box), ("稀有度", self.rarity_box), ("等級", level_box)]
        ):
            name = self.label(self.filters, color=TEXT, text=text)
            name.grid(row=row, column=0, sticky="w", padx=(2, 10), pady=3)
            widget.grid(row=row, column=1, sticky="we" if row < 2 else "w", pady=3)
            if row:
                self.cat_filters += [name, widget]

        self.rank_card = tk.Frame(
            self.right, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.rank_title = self.label(self.rank_card, size=12, color=ACCENT, bold=True, anchor="w")
        self.rank_title.pack(fill="x")
        self.rank_note = self.label(self.rank_card, size=8, color=MUTED, anchor="w", justify="left")
        self.rank_note.pack(side="bottom", fill="x", pady=(8, 0))
        self.ranks = self.build_table(
            self.rank_card, "名次", RANK_WIDTH, RANK_COLUMNS, self.open_rank, height=13,
        )

    def build_mine(self):
        self.mine_body = tk.Frame(self.left, bg=BG)
        self.login_view = tk.Frame(self.mine_body, bg=BG)
        self.cell_view = tk.Frame(self.mine_body, bg=BG)
        self.filling = True
        self.build_login()
        self.build_cell()

        self.mine_card = tk.Frame(
            self.right, bg=CARD, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.mine_title = self.label(self.mine_card, size=12, color=ACCENT, bold=True, anchor="w")
        self.mine_title.pack(fill="x")
        bar = tk.Frame(self.mine_card, bg=CARD)
        bar.pack(fill="x", pady=(6, 0))
        self.label(bar, text="找貓咪").pack(side="left")
        self.mine_query = tk.StringVar()
        tk.Entry(
            bar, textvariable=self.mine_query, font=(FONT, 11), width=14, fg=TEXT, relief="solid", bd=1,
        ).pack(side="left", padx=(6, 12))
        self.mine_rarity = tk.StringVar(value=ALL)
        box = ttk.Combobox(
            bar, textvariable=self.mine_rarity, state="readonly", font=(FONT, 11), width=9,
            values=[ALL] + self.cat_db.data["rarities"],
        )
        box.pack(side="left", padx=(0, 12))
        box.bind("<<ComboboxSelected>>", lambda _: self.list_mine())
        self.mine_owned = tk.BooleanVar()
        tk.Checkbutton(
            bar, text="只看我有的", variable=self.mine_owned, font=(FONT, 10),
            bg=CARD, fg=TEXT, activebackground=CARD, command=self.list_mine,
        ).pack(side="left")
        self.mine_query.trace_add("write", lambda *_: self.list_mine())

        self.mine = self.build_table(
            self.mine_card, "貓咪", MINE_NAME_WIDTH, MINE_COLUMNS,
            lambda row: self.cell_level_box.focus_set(), height=MINE_HEIGHT,
        )
        self.mine.bind("<<TreeviewSelect>>", lambda _: self.show_cell())
        scroll = self.mine.cget("yscrollcommand")
        self.mine_timer = None

        def on_scroll(first, last):
            self.root.tk.call(scroll, first, last)
            if not self.mine_timer:
                self.mine_timer = self.root.after(50, self.fill_mine_images)

        self.mine.config(yscrollcommand=on_scroll)
        self.mine_rows = []
        self.filling = False

    def build_login(self):
        view = self.login_view
        self.label(view, size=14, bold=True, text="登入或註冊").pack(anchor="w", pady=(4, 8))
        self.login_name = tk.StringVar()
        self.login_password = tk.StringVar()
        self.login_boxes = []
        for text, variable, show in (("名字", self.login_name, ""), ("密碼", self.login_password, "●")):
            self.label(view, color=MUTED, text=text).pack(anchor="w")
            entry = tk.Entry(
                view, textvariable=variable, show=show, font=(FONT, 14), fg=TEXT, relief="solid", bd=1,
            )
            entry.pack(fill="x", ipady=3, pady=(0, 8))
            entry.bind("<Return>", lambda _: self.sign_in(self.accounts.login))
            self.login_boxes.append(entry)
        bar = tk.Frame(view, bg=BG)
        bar.pack(fill="x")
        for text, action in (("登入", self.accounts.login), ("註冊", self.accounts.register)):
            tk.Button(
                bar, text=text, font=(FONT, 11, "bold"), relief="flat", bg=ACCENT, fg="white",
                command=lambda action=action: self.sign_in(action),
            ).pack(side="left", fill="x", expand=True, padx=2)
        width = round(LEFT_WIDTH * self.scale)
        self.login_error = self.label(view, color=ACCENT, anchor="w", justify="left", wraplength=width)
        self.login_error.pack(fill="x", pady=(8, 0))
        self.label(
            view, size=9, color=MUTED, anchor="w", justify="left", wraplength=width,
            text="第一次使用請按「註冊」，接著就可以一格一格輸入你有的貓咪。\n\n"
                 "這個帳號只能用在這個小工具，不是《貓咪大戰爭》的帳號。"
                 "不要用你在別的地方用過的密碼；忘記密碼沒有辦法找回來。",
        ).pack(fill="x", pady=(8, 0))

    def build_cell(self):
        view = self.cell_view
        head = tk.Frame(view, bg=BG)
        head.pack(fill="x", pady=(4, 8))
        self.hello = self.label(head, size=12, bold=True)
        self.hello.pack(side="left")
        tk.Button(
            head, text="登出", font=(FONT, 10), relief="flat", bg=CARD, fg=TEXT, command=self.sign_out,
        ).pack(side="right")

        card = tk.Frame(view, bg=CARD, padx=14, pady=10, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="x")
        self.cell_picture = self.label(card, size=9, color=MUTED, image=self.blank, compound="center")
        self.cell_picture.pack()
        width = round((LEFT_WIDTH - 30) * self.scale)
        self.cell_name = self.label(card, size=14, bold=True, wraplength=width)
        self.cell_name.pack()
        self.cell_info = self.label(card, color=MUTED)
        self.cell_info.pack()
        self.label(card, color=MUTED, text="你有這隻貓嗎？有的話是第幾型態？").pack(anchor="w", pady=(8, 2))
        bar = tk.Frame(card, bg=CARD)
        bar.pack(fill="x")
        self.cell_buttons = []
        for i in range(5):
            button = tk.Button(
                bar, text=f"第 {i} 型態" if i else "沒有", font=(FONT, 10), relief="flat",
                command=lambda i=i: self.set_cell(i),
            )
            button.grid(row=i // 3, column=i % 3, sticky="we", padx=2, pady=2)
            bar.columnconfigure(i % 3, weight=1, uniform="cell")
            self.cell_buttons.append(button)
        bar = tk.Frame(card, bg=CARD)
        bar.pack(fill="x", pady=(8, 0))
        self.label(bar, color=MUTED, text="等級（含 + 的等級）").pack(side="left")
        self.cell_level = tk.StringVar(value=MODES["mine"]["default"])
        self.cell_level.trace_add("write", lambda *_: self.change_level())
        self.cell_level_box = tk.Spinbox(
            bar, textvariable=self.cell_level, from_=1, to=130, width=5,
            font=(FONT, 14), fg=TEXT, relief="solid", bd=1,
        )
        self.cell_level_box.pack(side="right")
        self.cell_level_box.bind("<Return>", lambda _: self.next_cell(1))
        bar = tk.Frame(card, bg=CARD)
        bar.pack(fill="x", pady=(10, 0))
        for text, step in (("← 上一格", -1), ("下一格 →", 1)):
            tk.Button(
                bar, text=text, font=(FONT, 11, "bold"), relief="flat", bg=ACCENT, fg="white",
                command=lambda step=step: self.next_cell(step),
            ).pack(side="left", fill="x", expand=True, padx=2)

        bar = tk.Frame(view, bg=BG)
        bar.pack(fill="x", pady=(10, 0))
        for text, command in (
            ("複製搬家代碼", self.copy_code), ("貼上搬家代碼", self.paste_code), ("刪除帳號", self.delete_account),
        ):
            tk.Button(
                bar, text=text, font=(FONT, 9), relief="flat", bg=CARD, fg=TEXT, command=command,
            ).pack(side="left", fill="x", expand=True, padx=2)
        self.mine_message = self.label(
            view, size=9, color=MUTED, anchor="w", justify="left", wraplength=round(LEFT_WIDTH * self.scale),
        )
        self.mine_message.pack(fill="x", pady=(8, 0))

    def sign_in(self, action):
        try:
            action(self.login_name.get(), self.login_password.get())
        except (AccountError, OSError) as error:
            self.login_error.config(text=str(error))
            return
        self.show_mine()
        if not self.accounts.cats:
            self.mine_message.config(text="先初始化你的貓咪：一格一格選，填完按「下一格」或 Enter，會自動存檔。")

    def sign_out(self):
        self.accounts.logout()
        self.show_mine()

    def show_mine(self):
        login = self.accounts.name is not None
        self.login_view.pack_forget()
        self.cell_view.pack_forget()
        (self.cell_view if login else self.login_view).pack(fill="x")
        self.login_password.set("")
        self.login_error.config(text="")
        self.mine_message.config(text="")
        if login:
            self.hello.config(text=self.accounts.name + " 的貓咪")
        else:
            self.login_boxes[0].focus_set()
        self.list_mine()

    def list_mine(self):
        selected = self.mine.selection()
        self.mine.delete(*self.mine.get_children())
        self.mine_rows = []
        if self.accounts.name is None:
            self.mine_title.config(text="登入後就能輸入你的貓咪")
            return
        names = self.cat_db.data["rarities"]
        rarity = self.mine_rarity.get()
        found = None
        if self.mine_query.get().strip():
            found = {place[0] for place in self.cat_db.search(self.mine_query.get())}
        for cat_id in self.ranking.cats:
            cat = self.cat_db.cats[cat_id]
            if rarity != ALL and names[cat["rarity"]] != rarity:
                continue
            if found is not None and cat_id not in found:
                continue
            if self.mine_owned.get() and cat_id not in self.accounts.cats:
                continue
            self.mine_rows.append(cat_id)
            self.mine.insert("", "end", iid=str(cat_id))
            self.fill_row(cat_id)
        self.count_mine()
        row = selected[0] if selected and self.mine.exists(selected[0]) else None
        if row or self.mine_rows:
            self.pick_cell(row or str(self.mine_rows[0]))

    def count_mine(self):
        total, owned = len(self.ranking.cats), len(self.accounts.cats)
        self.mine_title.config(text=f"有 {owned} 隻／全部 {total} 隻")

    def fill_row(self, cat_id):
        cat = self.cat_db.cats[cat_id]
        form, level = self.accounts.cats.get(cat_id, (0, 0))
        self.mine.item(
            str(cat_id), text=" " + cat["forms"][max(form - 1, 0)]["name"],
            values=[
                self.cat_db.data["rarities"][cat["rarity"]],
                f"第 {form} 型態" if form else "沒有", level or "—",
            ],
            tags=("boss",) if form else (),
        )

    def mine_path(self, cat_id):
        form = self.accounts.cats.get(cat_id, (1, 0))[0]
        return image_path(cat_id, form - 1, self.cat_db.cats[cat_id]["eggs"])

    def fill_mine_images(self, start=True):
        self.mine_timer = None
        if self.mode != "mine" or not self.mine_rows:
            return
        first = int(self.mine.yview()[0] * len(self.mine_rows))
        missing = []
        for cat_id in self.mine_rows[first:first + MINE_HEIGHT + 2]:
            path = self.mine_path(cat_id)
            if self.get_photo(path):
                self.mine.item(str(cat_id), image=self.thumbs[path])
            else:
                missing.append(path)
        if start and missing:
            self.start_download(missing)

    def pick_cell(self, row):
        self.mine.selection_set(row)
        self.mine.focus(row)
        self.mine.see(row)

    def cell_id(self):
        selected = self.mine.selection()
        return int(selected[0]) if selected else None

    def show_cell(self):
        cat_id = self.cell_id()
        if cat_id is None or self.accounts.name is None:
            return
        cat = self.cat_db.cats[cat_id]
        form, level = self.accounts.cats.get(cat_id, (0, None))
        self.cell_name.config(text=cat["forms"][max(form - 1, 0)]["name"])
        self.cell_info.config(
            text=f"{self.cat_db.data['rarities'][cat['rarity']]}・"
                 f"第 {self.mine_rows.index(cat_id) + 1} 格，共 {len(self.mine_rows)} 格・上限 Lv {cat['max_level']}",
        )
        for i, button in enumerate(self.cell_buttons):
            button.grid() if i <= len(cat["forms"]) else button.grid_remove()
            button.config(bg=ACCENT if i == form else BG, fg="white" if i == form else TEXT)
        if level:
            self.filling = True
            self.cell_level.set(str(level))
            self.filling = False
        photo = self.get_photo(self.mine_path(cat_id))
        self.cell_picture.config(image=photo or self.blank)
        if not photo:
            self.start_download([self.mine_path(cat_id)])

    def set_cell(self, form):
        cat_id = self.cell_id()
        if cat_id is None:
            return
        level = self.cell_level.get()
        level = int(level) if level.isdecimal() else 1
        try:
            self.accounts.set_cat(cat_id, form, level)
        except (AccountError, OSError) as error:
            self.mine_message.config(text=f"沒有存檔成功：{error}")
            return
        self.fill_row(cat_id)
        self.count_mine()
        self.show_cell()
        self.fill_mine_images()

    def change_level(self):
        if self.filling or not self.cell_level.get().isdecimal():
            return
        cat_id = self.cell_id()
        if cat_id not in self.accounts.cats:
            return
        form, _ = self.accounts.cats[cat_id]
        level = int(self.cell_level.get())
        try:
            self.accounts.set_cat(cat_id, form, level)
        except (AccountError, OSError) as error:
            self.mine_message.config(text=f"沒有存檔成功：{error}")
            return
        self.fill_row(cat_id)

    def next_cell(self, step):
        cat_id = self.cell_id()
        if cat_id is not None:
            index = self.mine_rows.index(cat_id) + step
            self.pick_cell(str(self.mine_rows[max(0, min(index, len(self.mine_rows) - 1))]))

    def copy_code(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(make_code(self.accounts.cats))
        self.mine_message.config(text="已經複製！到網站版或別台電腦按「貼上搬家代碼」，貓咪就會搬過去。")

    def paste_code(self):
        try:
            cats = read_code(self.root.clipboard_get(), self.cat_db.cats)
        except tk.TclError:
            self.mine_message.config(text="剪貼簿是空的，請先複製代碼")
            return
        except AccountError as error:
            self.mine_message.config(text=str(error))
            return
        old = len(self.accounts.cats)
        if old and not messagebox.askyesno(
            TITLE, f"要用代碼裡的 {len(cats)} 隻貓，換掉現在的 {old} 隻嗎？", parent=self.root,
        ):
            return
        self.accounts.cats = cats
        self.accounts.save()
        self.list_mine()
        self.mine_message.config(text=f"搬好了，一共 {len(cats)} 隻貓")

    def delete_account(self):
        if messagebox.askyesno(
            TITLE, f"要刪除「{self.accounts.name}」和他的貓咪嗎？刪掉就找不回來了。", parent=self.root,
        ):
            self.accounts.delete()
            self.show_mine()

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
        self.show_advice()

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
        self.show_advice()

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
        query, place, star = self.query.get(), self.current, self.level.get()
        self.set_mode("enemy")
        self.show_back("← 回到關卡", lambda: self.back_to_stage(query, place, star))
        self.attack_percent = (line["enemy"], line["hp"], line["attack"])
        self.level.set(str(line["hp"]))
        self.choose(line["enemy"])

    def show_back(self, text, command):
        self.back_button.config(text=text, command=command)
        self.back_button.pack(anchor="w", pady=(6, 0))

    def choose_who(self, index):
        self.rank_who = ("cat", "enemy")[index]
        self.rank_trait.set(ALL)
        self.show_rank()

    def rank_stats(self):
        return CAT_STATS if self.rank_who == "cat" else ENEMY_STATS

    def choose_stat(self, index):
        _, key, high = self.rank_stats()[index]
        self.rank_choice[self.rank_who] = (key, high)
        self.show_rank()

    def choose_order(self, high):
        key, _ = self.rank_choice[self.rank_who]
        self.rank_choice[self.rank_who] = (key, high)
        self.show_rank()

    def show_rank(self):
        if self.mode != "rank" or not self.rank_level.get().isdecimal():
            return
        who, stats = self.rank_who, self.rank_stats()
        key, high = self.rank_choice[who]
        cat = who == "cat"

        def paint(button, active):
            button.config(bg=ACCENT if active else CARD, fg="white" if active else TEXT)

        paint(self.who_buttons[0], cat)
        paint(self.who_buttons[1], not cat)
        paint(self.order_buttons[0], high)
        paint(self.order_buttons[1], not high)
        for button, (text, name, _) in zip(self.stat_buttons, stats):
            button.config(text=text)
            paint(button, name == key)
        for widget in self.cat_filters:
            widget.grid() if cat else widget.grid_remove()
        self.trait_box.config(values=[ALL] + self.ranking.trait_names[who])

        trait = None if self.rank_trait.get() == ALL else self.rank_trait.get()
        if cat:
            names = self.cat_db.data["rarities"]
            rarity = self.rank_rarity.get()
            rarity = None if rarity == ALL else names.index(rarity)
            level = int(self.rank_level.get())
            self.rank_rows = self.ranking.rank_cats(key, high, level, rarity, trait)
            note = (
                "點兩下貓咪，可以看完整的數值。只列出前 100 名，精靈不能自己派出來，所以不算。\n"
                "每隻貓只列一個型態，就是排在最前面的那個；等級超過上限的貓，用上限來算。\n"
                "選屬性時，只列出能力是針對那個屬性的貓。"
            )
        else:
            self.rank_rows = self.ranking.rank_enemies(key, high, trait)
            note = (
                "點兩下敵人，可以看完整的數值。只列出前 100 名。\n"
                "全部用倍率 100% 來比，關卡裡的敵人會再乘上倍率。\n"
                "只會當敵城、或沒有出場過的敵人不算。"
            )

        title = next(text for text, name, _ in stats if name == key)
        self.rank_title.config(text=f"{'貓咪' if cat else '敵人'}{title}排行榜（{'從大到小' if high else '從小到大'}）")
        self.rank_note.config(text=note)
        self.ranks.heading("text", text=title)
        self.ranks.delete(*self.ranks.get_children())
        for i, row in enumerate(self.rank_rows):
            self.ranks.insert(
                "", "end", iid=str(i), text=f" {row['rank']}",
                values=[row[column[1]] for column in RANK_COLUMNS],
                tags=("boss",) if row["rank"] <= 3 else (),
            )
        self.stop_images()
        self.load_images(0, [])

    def rank_path(self, row):
        place = row["place"]
        if len(place) == 1:
            return enemy_image_path(*place)
        return image_path(*place, self.cat_db.cats[place[0]]["eggs"])

    def stop_images(self):
        if self.image_timer:
            self.root.after_cancel(self.image_timer)
            self.image_timer = None

    def load_images(self, start, missing):
        self.image_timer = None
        for i, row in enumerate(self.rank_rows[start:start + IMAGE_BATCH], start):
            path = self.rank_path(row)
            if self.get_photo(path):
                self.ranks.item(str(i), image=self.thumbs[path])
            else:
                missing.append(path)
        start += IMAGE_BATCH
        if start < len(self.rank_rows):
            self.image_timer = self.root.after(1, self.load_images, start, missing)
        elif missing:
            self.image_timer = self.root.after(DOWNLOAD_DELAY, self.download_rank, missing)

    def download_rank(self, missing):
        self.image_timer = None
        self.start_download(missing)

    def fill_rank_image(self, path):
        for i, row in enumerate(self.rank_rows):
            if self.rank_path(row) == path:
                self.ranks.item(str(i), image=self.thumbs[path])

    def open_rank(self, row):
        if not row:
            return
        place = self.rank_rows[int(row)]["place"]
        if len(place) == 1:
            self.set_mode("enemy")
            self.level.set("100")
            self.choose(*place)
        else:
            self.open_cat(place, self.rank_level.get())
        self.show_back("← 回到排行榜", lambda: self.back_to_rank(row))

    def back_to_rank(self, row):
        self.set_mode("rank")
        self.ranks.selection_set(row)
        self.ranks.focus(row)
        self.ranks.see(row)

    def back_to_stage(self, query, place, star):
        self.set_mode("stage")
        self.level.set(star)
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
                if self.mode == "rank":
                    self.fill_rank_image(path)
            if self.current is None:
                continue
            if self.image_paths()[0] == path:
                if image:
                    self.picture.config(image=self.photos[path], text="")
                else:
                    self.picture.config(image=self.blank, text="沒有圖片\n請檢查網路")
        if self.mode == "stage":
            self.fill_thumbs()
            self.fill_advice_images()
        if self.mode == "mine":
            self.fill_mine_images(False)
            cat_id = self.cell_id()
            if cat_id is not None:
                self.cell_picture.config(image=self.get_photo(self.mine_path(cat_id)) or self.blank)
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
            side += (self.bullets(self.gacha.lines(self.current[0])),)
        else:
            side = (self.bullets(stats["abilities"]) or "沒有特殊能力", stats["desc"] or "沒有介紹")
        self.detail.config(text=self.bullets(lines))
        for (_, label), text in zip(self.sections, side):
            label.config(text=text)

    def fill_cells(self, stats):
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
