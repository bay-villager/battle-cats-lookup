import difflib
import json
import unicodedata
from pathlib import Path

FPS = 30

TREASURE_BONUS = 2.5

CD_REDUCTION = 174 + 90

MIN_CD = 60

SINGLE, AREA, LONG_DISTANCE, OMNI = 1, 2, 4, 8

TREASURE_TRAITS = 0b1111111

ABILITY_TEXT = {
    1: "體力 {0}% 以下時攻擊力上升 {1}%",
    2: "{0}% 死前存活",
    3: "善於攻城（傷害 ×4）",
    4: "{0}% 會心一擊",
    5: "終結不死",
    6: "靈魂攻擊",
    7: "{0}% 破壞護盾",
    8: "{0}% 破壞惡魔盾",
    9: "{0}% 渾身一擊（攻擊力上升 {1}%）",
    10: "得到很多金錢",
    11: "鋼鐵特性",
    12: "{0}% 發射 Lv{1} 小波動",
    13: "{0}% 發射 Lv{1} 波動",
    14: "{0}% 發射 Lv{3} 小烈波（位置 {1}~{2}）",
    15: "{0}% 發射 Lv{3} 烈波（位置 {1}~{2}）",
    16: "波動滅止",
    17: "超生命體特效",
    18: "超獸特效（{0}% 攻擊無效 {1s}）",
    19: "終結魔女",
    20: "終結使徒",
    21: "{0}% 使攻擊力降到 {1}%，持續 {2b}",
    22: "{0}% 使動作停止 {1b}",
    23: "{0}% 使動作變慢 {1b}",
    24: "只能攻擊目標屬性",
    25: "善於攻擊",
    26: "很耐打",
    27: "超耐打",
    28: "超大傷害",
    29: "極度傷害",
    30: "{0}% 打飛",
    31: "{0}% 傳送",
    32: "{0}% 攻擊無效 {1b}",
    33: "{0}% 詛咒 {1b}",
    37: "一次攻擊",
    40: "烈波反擊",
    42: "超賢者特效",
    43: "召喚精靈",
    44: "鋼鐵殺手（減少目前體力 {0}%）",
    45: "{0}% 發出爆波",
    46: "怪人特效",
    47: "{0}% 延遲（減少 {1}% 生產進度）",
    48: "縮短生產時間 {0}%",
    50: "體力 {0}% 以下時妨害效果增強",
}

TALENT_TO_ABILITY = {
    1: 21, 2: 22, 3: 23, 4: 24, 5: 25, 6: 26, 7: 28, 8: 30,
    10: 1, 11: 2, 12: 3, 13: 4, 14: 5, 15: 7, 16: 10, 17: 13,
    23: 16, 50: 9, 51: 32, 56: 15, 58: 8, 59: 6, 60: 33, 62: 12,
    63: 17, 64: 18, 65: 14, 66: 42, 67: 45, 68: 40, 72: 48,
}

TALENT_TO_RESIST = {18: 0, 19: 1, 20: 2, 21: 3, 22: 4, 24: 8, 30: 6, 52: 7, 54: 5}

TALENT_TEXT = {
    25: "成本減少 {0} 元",
    26: "生產加快 {0b}",
    27: "移動速度增加 {0}",
    28: "擊退次數增加 {0}",
    31: "基本攻擊力上升 {0}%",
    32: "基本體力上升 {0}%",
    61: "攻擊間隔縮短 {0}%",
    70: "基本攻擊力上升+ {0}%",
    71: "基本體力上升+ {0}%",
}

TRAIT_TALENTS = {*range(33, 44), 57}

TALENT_FORM = 2


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(text.split()).replace("臺", "台").replace("説", "說")


def show_range(low, high):
    return f"{low}" if low == high else f"{low}→{high}"


def seconds(low, high=None):
    high = low if high is None else high
    return show_range(f"{round(low / FPS, 2):g}", f"{round(high / FPS, 2):g}") + " 秒"


def is_boosted(trait):
    return bool(trait & TREASURE_TRAITS and not trait & ~TREASURE_TRAITS)


def fill_text(text, values, boosted=False):
    for i, pair in enumerate(values):
        longer = [v * 6 // 5 if boosted else v for v in pair]
        text = text.replace(f"{{{i}b}}", seconds(*longer))
        text = text.replace(f"{{{i}s}}", seconds(*pair))
        text = text.replace(f"{{{i}}}", show_range(*pair))
    return text


def round_half_up(number):
    return int(number + 0.5)


class CatDatabase:
    def __init__(self, path=None):
        path = path or Path(__file__).with_name("cats.json")
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.version = self.data["version"]
        self.cats = self.data["cats"]

        self.names = []
        for cat_id, cat in enumerate(self.cats):
            for form_id, form in enumerate(cat["forms"]):
                for name in {form["name"], form["jp"]}:
                    if name:
                        self.names.append((normalize(name), cat_id, form_id))

    def search(self, text, limit=50):
        key = normalize(text)
        if not key:
            return []

        found = {}
        for name, cat_id, form_id in self.names:
            if key == name:
                score = 0
            elif name.startswith(key):
                score = 1
            elif key in name:
                score = 2
            else:
                continue
            rank = (score, len(name), cat_id, form_id)
            place = (cat_id, form_id)
            found[place] = min(rank, found.get(place, rank))

        if not found:
            close = difflib.get_close_matches(key, {n[0] for n in self.names}, n=5, cutoff=0.5)
            for name, cat_id, form_id in self.names:
                if name in close:
                    found.setdefault((cat_id, form_id), (close.index(name), 0, cat_id, form_id))

        return sorted(found, key=found.get)[:limit]

    def level_multiplier(self, cat_id, level):
        multiplier = 0.8
        start = 0
        for percent in self.data["level_curves"][self.cats[cat_id]["curve"]]:
            if level <= start:
                break
            multiplier += min(level - start, 10) * (percent / 100)
            start += 10
        return multiplier

    @staticmethod
    def pick_names(bits, names):
        return [name for i, name in enumerate(names) if bits >> i & 1]

    def stats(self, cat_id, form_id, level):
        cat = self.cats[cat_id]
        form = cat["forms"][form_id]

        level = max(1, min(level, cat["max_level"]))
        multiplier = self.level_multiplier(cat_id, level)

        def grow(base):
            return int(round_half_up(base * multiplier) * TREASURE_BONUS)

        hits = [grow(atk) for i, atk in enumerate(form["atk"]) if i == 0 or atk]
        attack = sum(hits)

        return {
            "id": cat_id,
            "name": form["name"],
            "jp": form["jp"],
            "desc": form["desc"],
            "rarity": self.data["rarities"][cat["rarity"]],
            "level": level,
            "max_level": cat["max_level"],
            "hp": grow(form["hp"]),
            "attack": attack,
            "hits": hits,
            "dps": round_half_up(attack * FPS / form["freq"]),
            "range": form["range"],
            "speed": form["speed"],
            "kb": form["kb"],
            "cost": form["price"] * 3 // 2,
            "freq": seconds(form["freq"]),
            "cd": seconds(max(MIN_CD, form["cd"] - CD_REDUCTION)),
            "attack_type": self.attack_type(form),
            "traits": self.pick_names(form["trait"], self.data["traits"]),
            "abilities": self.abilities(form),
            "immunes": self.pick_names(form["immunity"], self.data["immunes"]),
            "talents": self.talents(cat_id, form_id),
        }

    @staticmethod
    def attack_type(form):
        parts = ["範圍攻擊" if form["type"] & AREA else "單體攻擊"]
        if form["type"] & (LONG_DISTANCE | OMNI):
            parts.append("全方位攻擊" if form["type"] & OMNI else "遠距攻擊")
            zones = []
            for start, length in zip(form["ld_start"], form["ld_length"]):
                low, high = sorted((start, start + length))
                zone = f"{low}~{high}"
                if zone not in zones:
                    zones.append(zone)
            parts[-1] += " " + "、".join(zones)
        return "・".join(parts)

    def abilities(self, form):
        boosted = is_boosted(form["trait"])
        lines = []
        for number, values in form["abilities"]:
            text = ABILITY_TEXT.get(number)
            if text is None:
                continue
            lines.append(fill_text(text, [(v, v) for v in values], boosted))
        return lines

    def talents(self, cat_id, form_id):
        result = {"traits": [], "normal": [], "super": []}
        cat = self.cats[cat_id]
        talents = cat["talents"]
        if not talents:
            return result

        form = cat["forms"][max(form_id, TALENT_FORM)]
        boosted = is_boosted(form["trait"] | talents["trait"])
        result["traits"] = self.pick_names(talents["trait"], self.data["traits"])
        for talent in talents["items"]:
            text = self.talent_text(talent, form, boosted)
            if talent["max_level"] > 1:
                text += f"（最高 Lv{talent['max_level']}）"
            result["super" if talent["super"] else "normal"].append(text)
        return result

    def talent_text(self, talent, form, boosted):
        number = talent["type"]
        name = self.data["talent_names"][number]

        ability = TALENT_TO_ABILITY.get(number)
        if ability:
            old = dict(form["abilities"]).get(ability)
            low, high = (
                self.talent_ability(ability, [pair[i] for pair in talent["values"]], old)
                for i in (0, 1)
            )
            return fill_text(ABILITY_TEXT[ability], list(zip(low, high)), boosted)

        if number in TALENT_TO_RESIST:
            resist = self.data["resists"][TALENT_TO_RESIST[number]]
            return resist.replace("$ %", show_range(*talent["values"][0]) + "%")

        if number in TALENT_TEXT:
            values = talent["values"]
            if number == 25:
                values = [[v * 3 // 2 for v in values[0]]]
            return fill_text(TALENT_TEXT[number], values)

        if number in TRAIT_TALENTS:
            return "新增屬性：" + name.removeprefix("屬性 ")

        return name

    @staticmethod
    def talent_ability(ability, values, old):
        a, b, c, d = values
        old = old or [0, 0, 0, 0]
        if ability == 21:
            return [a + old[0], (100 - c if c else 0) + old[1], b + old[2]]
        if ability == 1:
            return [old[0] or 100 - a, b + old[1]]
        if ability in (14, 15):
            return [a + old[0], c // 4, c // 4 + d // 4, b + old[3]]
        if ability == 45:
            return [a + old[0], b // 4, (b + c) // 4]
        if ability in (18, 48):
            return [a, b]
        if ability in (2, 4, 7, 8, 30):
            return [a + old[0]]
        if ability in (9, 12, 13, 22, 23, 32, 33):
            return [a + old[0], b + old[1]]
        return []
