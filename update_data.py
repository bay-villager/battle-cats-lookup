import csv
import io
import json
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/battlecatsinfo/battlecatsinfo.github.io/HEAD/data/"

OUTPUT = Path(__file__).with_name("cats.json")
ENEMY_OUTPUT = Path(__file__).with_name("enemies.json")


def download(name):
    with urllib.request.urlopen(BASE_URL + name, timeout=30) as response:
        return response.read().decode("utf-8").replace("説", "說")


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


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    print("下載資料中……")
    cat_rows = read_tsv("cat.tsv")
    form_rows = read_tsv("catstat.tsv")
    enemy_rows = read_tsv("enemy.tsv")
    scheme = json.loads(download("units_scheme.json"))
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
    save(OUTPUT, data)
    save(ENEMY_OUTPUT, enemy_data)
    print(f"完成！共 {len(cats)} 隻貓、{len(form_rows)} 個型態、{len(enemy_rows)} 個敵人，台版 {version['taiwan']}")


if __name__ == "__main__":
    main()
