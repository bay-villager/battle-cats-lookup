import csv
import io
import json
import time
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/battlecatsinfo/battlecatsinfo.github.io/HEAD/data/"

OUTPUT = Path(__file__).with_name("cats.json")
ENEMY_OUTPUT = Path(__file__).with_name("enemies.json")
STAGE_OUTPUT = Path(__file__).with_name("stages.json")
GACHA_OUTPUT = Path(__file__).with_name("gacha.json")

GROUP_ORDER = [3, 0, 9, 16]

TRIES = 8


def download(name):
    for left in reversed(range(TRIES)):
        try:
            with urllib.request.urlopen(BASE_URL + name, timeout=30) as response:
                return response.read().decode("utf-8").replace("説", "說")
        except OSError:
            if not left:
                raise
            time.sleep(2)


def read_tsv(name):
    text = download(name)
    return list(csv.DictReader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE))


def split_numbers(text):
    return [int(n) for n in text.split("|")] if text else []


def parse_abilities(text):
    result = []
    for part in filter(None, text.split("|")):
        if "@" in part:
            number, values = part.split("@")
            result.append([int(number), [int(v) for v in values.split("!")]])
        else:
            number, value = part.split("&")
            result.append([int(number), [int(value)] if value else []])
    return result


def parse_talents(text):
    numbers = split_numbers(text)
    if not numbers:
        return None
    items = []
    for i in range(1, len(numbers), 14):
        block = numbers[i:i + 14]
        if len(block) < 14 or not block[0]:
            break
        items.append({
            "type": block[0],
            "max_level": block[1] or 1,
            "values": [block[k:k + 2] for k in range(2, 10, 2)],
            "super": block[13] == 1,
        })
    return {"trait": numbers[0], "items": items}


def convert_form(row):
    return {
        "name": row["name_tw"],
        "jp": row["name_jp"],
        "price": int(row["price"]),
        "desc": row["description"].replace("|", ""),
        "hp": int(row["health_point"]),
        "kb": int(row["knockbacks"]),
        "speed": int(row["speed"]),
        "range": int(row["range"]),
        "atk": [int(row[f"attack_power_{i}"]) for i in (1, 2, 3)],
        "freq": int(row["attack_frequency"]),
        "type": int(row["attack_type"]),
        "trait": int(row["trait"]),
        "ld_start": split_numbers(row["long_distance_1"]),
        "ld_length": split_numbers(row["long_distance_2"]),
        "immunity": int(row["immunity"]),
        "abilities": parse_abilities(row["ability"]),
        "cd": int(row["cd"]),
    }


def convert_enemy(row):
    name = row["name_tw"] or row["name_jp"] or row["name_fandom"].replace("_", " ")
    return {
        "name": name or "未命名敵人",
        "jp": row["name_jp"],
        "desc": row["description"].replace("|", ""),
        "hp": int(row["health_point"]),
        "kb": int(row["knockbacks"]),
        "speed": int(row["speed"]),
        "range": int(row["range"]),
        "atk": [int(row[f"attack_power_{i}"]) for i in (1, 2, 3)],
        "windup": int(row["preswing_1"]),
        "freq": int(row["attack_frequency"]),
        "type": int(row["attack_type"]),
        "trait": int(row["trait"]),
        "ld_start": split_numbers(row["long_distance_1"]),
        "ld_length": split_numbers(row["long_distance_2"]),
        "immunity": int(row["immunity"]),
        "abilities": parse_abilities(row["ability"]),
        "money": int(row["earn"]),
        "star": int(row["star"] or 0),
    }


def convert_enemy_line(text):
    parts = text.split(",")
    hp, _, attack = parts[7].partition("+")
    hp = int(hp or "2s", 36)
    kind = parts[6]
    line = [
        int(parts[0], 36),
        int(parts[1] or 0),
        int(parts[2] or 0),
        int(parts[3] or 0),
        int(parts[4] or 0),
        int(parts[5]),
        int(kind[0]),
        int(len(kind) == 2),
        hp,
        int(attack, 36) if attack else hp,
    ]
    if len(parts) > 8 and parts[8]:
        line.append(int(parts[8]))
    return line


def convert_stage(row):
    return {
        "id": int(row["id"], 36),
        "name": row["name_tw"],
        "jp": row["name_jp"],
        "xp": int(row["xp"], 36),
        "hp": int(row["health"]),
        "energy": int(row["energy"], 36),
        "len": int(row["len"]),
        "max": int(row["max"]),
        "diff": float(row["difficulty"]) if row["difficulty"] else None,
        "flags": int(row["flags"] or 0),
        "rand": int(row["rand"]),
        "drop": [[int(n) for n in part.split(",")] for part in row["drop"].split("|") if part],
        "lines": [convert_enemy_line(part) for part in row["enemy_lines"].split("|")],
    }


def convert_map(row):
    number = int(row["id"], 36)
    name, jp = row["name_tw"], row["name_jp"]
    if number // 1000 == 17:
        name = f"{name or jp} {number % 1000 + 1}"
    return number, {
        "name": name,
        "jp": jp,
        "stars": [int(n) for n in (row["stars"] or "100").split(",")],
        "flags": int(row["flags"] or 0),
        "special": row["specialcond"],
        "combos": row["invalid_combo"],
        "limit": [[int(n) for n in part.split(",")] for part in row["limit"].split("|") if part],
    }


def convert_rewards(rows, cats):
    result = {}
    for row in rows:
        name = row["reward"]
        if name[0] in "$#":
            form = cats[int(name[1:])]["forms"][0 if name[0] == "$" else -1]
            name = form["name"] or form["jp"]
            if row["reward"][0] == "#":
                name += "（型態解放）"
        result[row["id"]] = name
    return result


def convert_limit_groups(groups, cats):
    def name_of(number):
        form = cats[number]["forms"][0]
        return form["name"] or form["jp"]

    return {key: [kind, [name_of(n) for n in numbers]] for key, (kind, numbers) in groups.items()}


def convert_gacha(pools, cat_rows):
    names, chances = [], {}
    for pool in pools:
        rates = pool.get("group_rates")
        if pool["type"] == "category" or not rates:
            continue
        if pool["type"] != "rare":
            rates = rates[::2]
        found = {}
        for group, rate in zip(pool["group_items"], rates):
            for kind, number in group:
                if kind == "unit" and rate:
                    found[number] = found.get(number, 0) + rate / 100 / len(group)
        for number, percent in found.items():
            chances.setdefault(number, []).append([len(names), round(percent, 6)])
        if found:
            names.append(pool["tw_name"])
    for places in chances.values():
        places.sort(key=lambda place: (-place[1], place[0]))
    return {
        "pools": names,
        "chances": {str(number): chances[number] for number in sorted(chances)},
        "obtain": {str(i): row["obtain"] for i, row in enumerate(cat_rows) if row["obtain"]},
    }


def stage_order(stage):
    group = stage["id"] // 1000000
    order = GROUP_ORDER.index(group) if group in GROUP_ORDER else len(GROUP_ORDER)
    return order, stage["id"]


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    print("下載資料中……")
    cat_rows = read_tsv("cat.tsv")
    form_rows = read_tsv("catstat.tsv")
    enemy_rows = read_tsv("enemy.tsv")
    stage_rows = read_tsv("stage.tsv")
    map_rows = read_tsv("map.tsv")
    reward_rows = read_tsv("reward.tsv")
    scheme = json.loads(download("units_scheme.json"))
    stage_scheme = json.loads(download("stage_scheme.json"))
    pools = json.loads(download("pools.json"))
    version = json.loads(download("config.json"))

    cats = []
    for row in cat_rows:
        cats.append({
            "rarity": int(row["rarity"]),
            "max_level": int(row["max_base_level"]) + int(row["max_plus_level"]),
            "curve": int(row["level_curve"]),
            "eggs": [int(n) for n in row["egg_id"].split(",") if n],
            "talents": parse_talents(row["talents"]),
            "forms": [],
        })

    for row in form_rows:
        cats[int(row["id"])]["forms"].append(convert_form(row))

    data = {
        "version": version["taiwan"],
        "rarities": scheme["rarities"],
        "traits": scheme["traits"]["names"],
        "immunes": scheme["immunes"],
        "resists": scheme["resists"],
        "talent_names": scheme["talents"]["names"],
        "level_curves": scheme["levelcurves"],
        "cats": cats,
    }
    enemy_data = {
        "version": version["taiwan"],
        "traits": scheme["traits"]["names"],
        "star_alien": scheme["traits"]["stared_alien"],
        "immunes": scheme["immunes"],
        "enemies": [convert_enemy(row) for row in enemy_rows],
    }
    stage_data = {
        "groups": [group["name"] for group in stage_scheme["categories"]["default"]],
        "rarities": scheme["rarities"],
        "rewards": convert_rewards(reward_rows, cats),
        "limit_groups": convert_limit_groups(stage_scheme["limit_groups"], cats),
        "maps": dict(convert_map(row) for row in map_rows),
        "stages": sorted((convert_stage(row) for row in stage_rows), key=stage_order),
    }
    save(OUTPUT, data)
    save(ENEMY_OUTPUT, enemy_data)
    save(STAGE_OUTPUT, stage_data)
    save(GACHA_OUTPUT, convert_gacha(pools, cat_rows))
    print(f"完成！共 {len(cats)} 隻貓、{len(form_rows)} 個型態、{len(enemy_rows)} 個敵人、{len(stage_rows)} 個關卡，台版 {version['taiwan']}")


if __name__ == "__main__":
    main()
