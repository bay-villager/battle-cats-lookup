from cat_data import CD_REDUCTION, MIN_CD, pick_names

CAT_STATS = [
    ("體力", "hp", True), ("攻擊力", "attack", True), ("DPS", "dps", True),
    ("射程", "range", True), ("速度", "speed", True), ("擊退", "kb", True),
    ("成本", "cost", False), ("攻擊頻率", "freq", False), ("再生產", "cd", False),
]

ENEMY_STATS = [
    ("體力", "hp", True), ("攻擊力", "attack", True), ("DPS", "dps", True),
    ("射程", "range", True), ("速度", "speed", True), ("擊退", "kb", True),
    ("掉落金錢", "money", True), ("攻擊頻率", "freq", False), ("攻擊前搖", "windup", False),
]


class Ranking:
    def __init__(self, cat_db, enemy_db, stage_db):
        self.cat_db = cat_db
        self.enemy_db = enemy_db

        self.walkers = sorted({
            line[0] for stage in stage_db.stages for line in stage["lines"] if not line[7]
        })
        self.cats = [
            cat_id for cat_id, cat in enumerate(cat_db.cats) if cat["forms"][0]["price"]
        ]
        cat_traits = {
            name for cat_id in self.cats for form in cat_db.cats[cat_id]["forms"]
            for name in self.cat_traits(form)
        }
        enemy_traits = {name for number in self.walkers for name in self.enemy_traits(number)}
        order = cat_db.data["traits"] + [enemy_db.data["star_alien"]]
        self.trait_names = {
            "cat": [name for name in order if name in cat_traits],
            "enemy": [name for name in order if name in enemy_traits],
        }

    def cat_traits(self, form):
        return pick_names(form["trait"], self.cat_db.data["traits"])

    def enemy_traits(self, number):
        return self.enemy_db.traits(self.enemy_db.enemies[number])

    @staticmethod
    def cat_value(form, stats, key):
        if key == "freq":
            return form["freq"]
        if key == "cd":
            return max(MIN_CD, form["cd"] - CD_REDUCTION)
        return stats[key]

    def rank_cats(self, key, high, level, rarity=None, trait=None, limit=100):
        rows = []
        for cat_id in self.cats:
            cat = self.cat_db.cats[cat_id]
            if rarity is not None and cat["rarity"] != rarity:
                continue
            best = None
            for form_id, form in enumerate(cat["forms"]):
                if trait and trait not in self.cat_traits(form):
                    continue
                stats = self.cat_db.stats(cat_id, form_id, level)
                value = self.cat_value(form, stats, key)
                if best is None or value == best["value"] or (value > best["value"]) == high:
                    best = {
                        "place": (cat_id, form_id),
                        "name": stats["name"],
                        "value": value,
                        "text": self.show(stats[key]),
                        "info": f"{stats['rarity']}・Lv {stats['level']}・第 {form_id + 1} 型態",
                    }
            if best:
                rows.append(best)
        return self.give_places(rows, high, limit)

    def rank_enemies(self, key, high, trait=None, limit=100):
        rows = []
        for number in self.walkers:
            traits = self.enemy_traits(number)
            if trait and trait not in traits:
                continue
            stats = self.enemy_db.stats(number, 100)
            enemy = self.enemy_db.enemies[number]
            rows.append({
                "place": (number,),
                "name": stats["name"],
                "value": enemy[key] if key in ("freq", "windup") else stats[key],
                "text": self.show(stats[key]),
                "info": "、".join(traits) or "沒有屬性",
            })
        return self.give_places(rows, high, limit)

    @staticmethod
    def show(value):
        return f"{value:,}" if isinstance(value, int) else value

    @staticmethod
    def give_places(rows, high, limit):
        rows.sort(key=lambda row: (-row["value"] if high else row["value"], row["place"]))
        for i, row in enumerate(rows):
            same = i and rows[i - 1]["value"] == row["value"]
            row["rank"] = rows[i - 1]["rank"] if same else i + 1
        return rows[:limit]
