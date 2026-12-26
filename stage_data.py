import json
from collections import Counter
from pathlib import Path

from cat_data import FPS, normalize, pick_names, search_names

MAIN, DOJO, RANKING, CATAMIN, POINT = 3, 5, 7, 10, 19

LEGENDS = {0, 9, 16}

NO_SWEEP = {5, 7, 8, 15}

XP_BONUS = 4.7

WORLD_MAP = 3000

MOONS = {3000047: 0, 3000049: 1, 3000050: 2}

NO_CONTINUE, CASTLE_SHIELD, CASTLE_GROWS = 1, 2, 8

MAP_NO_SWEEP, MAP_CLOSED, MAP_MONEY = 2, 16, 32


def show_seconds(frames):
    return f"{round(frames / FPS, 2):g}"


def show_percent(number):
    if number >= 100000:
        return f"{round(number / 10000, 2):g} 萬%"
    return f"{number}%"


def merge_limits(limits):
    result = {"rare": 0, "num": 0, "line": 0, "min": 0, "max": 0, "group": 0}
    for _, _, rare, num, line, low, high, group in limits:
        if rare:
            result["rare"] = result["rare"] & rare if result["rare"] else rare
        for key, value in (("num", num), ("max", high)):
            if value:
                result[key] = min(result[key], value) if result[key] else value
        result["line"] |= line
        result["min"] = max(result["min"], low)
        result["group"] = result["group"] or group
    return result


class StageDatabase:
    def __init__(self, enemies, path=None):
        path = path or Path(__file__).with_name("stages.json")
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.enemies = enemies
        self.stages = self.data["stages"]
        self.maps = {int(number): info for number, info in self.data["maps"].items()}

        self.map_starts = {}
        for index, stage in enumerate(self.stages):
            self.map_starts.setdefault(stage["id"] // 1000, index)

        self.map_sizes = Counter(stage["id"] // 1000 for stage in self.stages)

        self.names = []
        map_names = {
            number: {normalize(name) for name in (info["name"], info["jp"]) if name}
            for number, info in self.maps.items()
        }
        for index, stage in enumerate(self.stages):
            place = (index,)
            stage_names = {normalize(name) for name in (stage["name"], stage["jp"]) if name}
            for map_name in map_names[stage["id"] // 1000]:
                self.names.append((map_name, place))
                self.names += [(map_name + name, place) for name in stage_names]
            self.names += [(name, place) for name in stage_names]

    def search(self, text, limit=200):
        if not normalize(text):
            return [(None, number) for number in self.map_sizes]
        return search_names(self.names, text, limit)

    def map_of(self, stage):
        return self.maps[stage["id"] // 1000]

    def stage_name(self, index):
        return self.stages[index]["name"] or self.stages[index]["jp"] or "沒有名字的關卡"

    def map_name(self, index):
        return self.name_of_map(self.stages[index]["id"] // 1000)

    def name_of_map(self, number):
        return self.maps[number]["name"] or self.maps[number]["jp"]

    def result_text(self, index, number=None):
        if index is None:
            group = self.data["groups"][number // 1000]
            return f"{self.name_of_map(number)}　（{group}・{self.map_sizes[number]} 關）"
        return f"{self.stage_name(index)}　（{self.map_name(index)}）"

    def stars(self, index):
        stage = self.stages[index]
        crowns = self.map_of(stage)["stars"]
        number = stage["id"]
        if number in MOONS:
            chapter = MOONS[number]
            return [(f"第 {chapter + 1} 章", crowns[chapter])]
        if number // 1000 == WORLD_MAP and number < min(MOONS):
            return [(f"第 {i + 1} 章", crown) for i, crown in enumerate(crowns)]
        return [(f"{i + 1}★", crown) for i, crown in enumerate(crowns)]

    def stats(self, index, star):
        stage = self.stages[index]
        area = self.map_of(stage)
        group = stage["id"] // 1000000
        stars = self.stars(index)
        star = max(1, min(star, len(stars)))
        crown = stars[star - 1][1]

        hp = stage["hp"]
        if stage["flags"] & CASTLE_GROWS:
            hp = hp * crown // 100
        lines = [self.enemy_line(line, crown, self.counts_damage(stage)) for line in stage["lines"]]
        return {
            "id": stage["id"],
            "name": self.stage_name(index),
            "group": self.data["groups"][group],
            "map": self.map_name(index),
            "star": star,
            "stars": stars,
            "crown": f"{crown}%",
            "hp": hp,
            "energy": self.energy(stage, group),
            "xp": self.xp(stage, group),
            "len": stage["len"],
            "max": stage["max"],
            "diff": "未知" if stage["diff"] is None else f"{stage['diff']:g}",
            "kinds": len({line["enemy"] for line in lines}),
            "continue": "不可以" if stage["flags"] & NO_CONTINUE else "可以",
            "lines": lines,
            "rewards": self.rewards(stage),
            "limits": self.limits(stage, star),
            "notes": self.notes(stage, area, group, any(line["base"] for line in lines)),
        }

    def enemy_order(self, index):
        lines = sorted(self.stages[index]["lines"], key=lambda line: not line[6])
        return list(dict.fromkeys(line[0] for line in lines))

    @staticmethod
    def counts_damage(stage):
        group = stage["id"] // 1000000
        if group in (DOJO, RANKING):
            return True
        return group == POINT and any(line[5] > 100 for line in stage["lines"])

    def enemy_line(self, line, crown, damage):
        enemy, count, start, wait_min, wait_max, castle, boss, base, hp, attack, *kills = line

        hp = hp * crown // 100
        if not base:
            attack = attack * crown // 100

        name = self.enemies[enemy]["name"]
        if base:
            name += "（敵城）"
        elif boss:
            name += "（魔王）"

        if base:
            when = "一開始"
        elif damage:
            when = f"傷害 {castle:,}" if castle else "一開始"
        else:
            when = f"{min(castle, 100)}%"
        if kills:
            when = ("" if castle >= 100 else when + "・") + f"貓倒 {kills[0]} 隻"

        if start < 0:
            first = f"達標後 {show_seconds(-start)} 秒"
        elif castle < 100 and not base and not damage:
            first = "達標馬上"
        else:
            first = show_seconds(start) + " 秒"

        wait = "—"
        if wait_min:
            wait = show_seconds(wait_min)
            if wait_max and wait_max != wait_min:
                wait += "~" + show_seconds(wait_max)
            wait += " 秒"
        return {
            "enemy": enemy,
            "name": name,
            "boss": bool(boss),
            "base": bool(base),
            "hp": hp,
            "attack": attack,
            "percent": show_percent(hp) if hp == attack else f"{show_percent(hp)}／{show_percent(attack)}",
            "count": count or "無限",
            "castle": when,
            "start": first,
            "wait": wait,
        }

    def energy(self, stage, group):
        energy = stage["energy"]
        if group == CATAMIN:
            return f"喵力達{'ABC'[energy // 1000]} ×{energy % 1000}"
        if energy > 1000:
            return f"{self.data['rewards'][str(energy // 1000)]} ×{energy % 1000}"
        return energy

    @staticmethod
    def xp(stage, group):
        if group == MAIN:
            return 1000 + min(stage["id"] % 1000, 47) * 300
        return int(stage["xp"] * (9 if group in LEGENDS else 1) * XP_BONUS)

    @staticmethod
    def chances(stage):
        numbers = [drop[0] for drop in stage["drop"]]
        total, rand = sum(numbers), stage["rand"]
        if total == 1000:
            return [n / 10 for n in numbers]
        if rand == -3:
            return [100 // len(numbers)] * len(numbers)
        if total > 100 and rand in (0, 1):
            result, rest = [], 100
            for i, n in enumerate(numbers):
                if i == 0 and n == 100:
                    result.append(100)
                    continue
                result.append(rest * n / 100)
                rest -= result[-1]
            return result
        if rand == -4:
            return [n * 100 / total for n in numbers]
        return numbers

    def rewards(self, stage):
        if not stage["drop"]:
            return []
        result = []
        for i, (chance, (_, item, count)) in enumerate(zip(self.chances(stage), stage["drop"])):
            if not chance:
                continue
            name = self.data["rewards"].get(str(item), "未知的獎勵")
            text = f"{name} ×{count:,}（{round(chance, 1):g}%"
            if stage["rand"] == -3 or i == 0 and (stage["rand"] in (1, 2) or 1000 <= item < 30000):
                text += "，限一次"
            result.append(text + "）")
        return result

    def limit_of(self, stage, star):
        return merge_limits(
            limit for limit in self.map_of(stage)["limit"]
            if limit[0] in (-1, star - 1) and limit[1] in (-1, stage["id"] % 1000)
        )

    def limits(self, stage, star):
        limit = self.limit_of(stage, star)
        result = []
        if limit["rare"]:
            result.append("只能用" + "、".join(pick_names(limit["rare"], self.data["rarities"])))
        if limit["num"]:
            result.append(f"最多出戰 {limit['num']} 隻")
        if limit["min"]:
            result.append(f"成本要 {limit['min']} 元以上")
        if limit["max"]:
            result.append(f"成本要 {limit['max']} 元以下")
        if limit["line"]:
            result.append("只能用出陣列表第 1 頁")
        if limit["group"]:
            kind, names = self.data["limit_groups"][str(limit["group"])]
            result.append(("不能用：" if kind == 2 else "只能用：") + "、".join(names))
        return result

    @staticmethod
    def notes(stage, area, group, enemy_castle):
        result = []
        if enemy_castle:
            result.append("敵城本身就是敵人，體力要看「出場敵人」裡寫「敵城」的那一個")
        if stage["flags"] & CASTLE_SHIELD:
            result.append("不能速攻（敵城有護盾）")
        if group in NO_SWEEP or area["flags"] & MAP_NO_SWEEP:
            result.append("不能掃蕩")
        if area["flags"] & MAP_MONEY:
            result.append("打倒敵人可以拿到錢")
        if area["flags"] & MAP_CLOSED:
            result.append("日版已經不再開放這張地圖")
        return result + [text for text in (area["special"], area["combos"]) if text]
