import json
from pathlib import Path

from cat_data import (
    ABILITY_TEXT, FPS, attack_type, fill_text, normalize, pick_names,
    round_half_up, search_names, seconds,
)

MONEY_BONUS = 3.95

ENEMY_ABILITY_TEXT = ABILITY_TEXT | {
    34: "進入射程時鑽地 {1} 距離（{0} 次）",
    35: "擊倒 {1s}後以 {2}% 體力復活（{0} 次）",
    36: "{0}% 毒擊（減少角色最大體力的 {1}%）",
    38: "護盾 {0}",
    39: "惡魔盾 {0}（擊退時恢復 {1}%）",
    41: "死後 {0}% 發射 Lv{3} 烈波（位置 {1}~{2}）",
}

WARP, BURROW, REVIVE, DEMON_SHIELD = 31, 34, 35, 39

ALIEN = 5


class EnemyDatabase:
    def __init__(self, path=None):
        path = path or Path(__file__).with_name("enemies.json")
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.version = self.data["version"]
        self.enemies = self.data["enemies"]
        self.names = [
            (normalize(name), (enemy_id,))
            for enemy_id, enemy in enumerate(self.enemies)
            for name in {enemy["name"], enemy["jp"]} if name
        ]

    def search(self, text, limit=50):
        if not normalize(text):
            return [(enemy_id,) for enemy_id in range(len(self.enemies))]
        return search_names(self.names, text, limit)

    def traits(self, enemy):
        names = pick_names(enemy["trait"], self.data["traits"])
        if enemy["star"] == 1 and enemy["trait"] >> ALIEN & 1:
            names[names.index(self.data["traits"][ALIEN])] = self.data["star_alien"]
        return names

    def stats(self, enemy_id, percent, attack_percent=None):
        enemy = self.enemies[enemy_id]
        percent = max(1, percent)
        if attack_percent is None:
            attack_percent = percent

        def grow(base, times=percent):
            return round_half_up(base * times / 100)

        hits = [grow(atk, attack_percent) for i, atk in enumerate(enemy["atk"]) if i == 0 or atk]
        attack = sum(hits)
        return {
            "id": enemy_id,
            "name": enemy["name"],
            "jp": enemy["jp"],
            "desc": enemy["desc"],
            "percent": percent,
            "attack_percent": attack_percent,
            "hp": grow(enemy["hp"]),
            "attack": attack,
            "hits": hits,
            "dps": round_half_up(attack * FPS / enemy["freq"]),
            "range": enemy["range"],
            "speed": enemy["speed"],
            "kb": enemy["kb"],
            "money": int(enemy["money"] * MONEY_BONUS),
            "freq": seconds(enemy["freq"]),
            "windup": seconds(enemy["windup"]),
            "attack_type": attack_type(enemy),
            "traits": self.traits(enemy),
            "immunes": pick_names(enemy["immunity"], self.data["immunes"]),
            "abilities": self.abilities(enemy, grow),
        }

    @staticmethod
    def abilities(enemy, grow):
        lines = []
        for number, values in enemy["abilities"]:
            text = ENEMY_ABILITY_TEXT.get(number)
            if text is None:
                continue
            values = list(values)
            if number == WARP:
                way = "前" if values[2] < 0 else "後"
                text = f"{{0}}% 往{way}傳送 {{2}} 距離，持續 {{1s}}"
                values[2] = abs(values[2])
            elif number in (BURROW, REVIVE) and values[0] == -1:
                text = text.replace("{0} 次", "無限次")
            elif number == DEMON_SHIELD:
                values[0] = grow(values[0])
            lines.append(fill_text(text, [(v, v) for v in values]))
        return lines
