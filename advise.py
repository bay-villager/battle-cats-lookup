import math

from cat_data import CD_REDUCTION, FPS, MIN_CD, TREASURE_TRAITS, pick_names

SIGN_GIRL = 21

METAL, EVA, WITCH, BEAST, BARON, SAGE, KAIJIN = 3, 9, 10, 13, 14, 15, 16

HUNTERS = {
    20: (EVA, 5, 5), 19: (WITCH, 5, 10), 18: (BEAST, 2.5, 1 / 0.6),
    17: (BARON, 1.6, 1 / 0.7), 42: (SAGE, 1.2, 2), 46: (KAIJIN, 2.5, 2.5),
}

STRONGER = {28: (4, 3), 29: (6, 5), 25: (1.8, 1.5)}
TOUGHER = {26: (5, 4), 27: (7, 6), 25: (2.5, 2)}

CONTROLS = {
    22: ("停止", 1, 1), 23: ("變慢", 0.6, 2), 30: ("打飛", 0.6, 3), 21: ("攻擊力下降", 0.5, 5),
}

THREATS = {12: 0, 13: 0, 22: 1, 23: 2, 30: 3, 14: 4, 15: 4, 41: 4, 21: 5, 31: 6, 33: 7, 36: 8, 45: 10, 47: 11}

TEAM = [("damage", "輸出", 5), ("control", "妨害", 2), ("wall", "擋牆", 3)]

AREA, SUICIDE, ONLY_TARGET, CRIT, METAL_KILLER = 2, 37, 24, 4, 44

WALL_COST, WALL_SECONDS = 1200, 15


class Advisor:
    def __init__(self, cat_db, enemy_db, stage_db):
        self.cat_db = cat_db
        self.enemy_db = enemy_db
        self.stage_db = stage_db

    def enemies(self, index, star):
        lines = self.stage_db.stats(index, star)["lines"]
        walkers = [line for line in lines if not line["base"] and line["enemy"] != SIGN_GIRL]
        weights = {}
        for line in walkers or lines:
            number = line["enemy"]
            hp = self.enemy_db.enemies[number]["hp"] * line["hp"] / 100
            count = 5 if line["count"] == "無限" else min(line["count"], 5)
            weight = math.sqrt(hp * count) * (2 if line["boss"] else 1)
            weights[number] = max(weight, weights.get(number, 0))
        total = sum(weights.values())
        return [(number, weights[number] / total) for number in sorted(weights)]

    def allowed(self, limit, cat_id):
        cat = self.cat_db.cats[cat_id]
        cost = cat["forms"][0]["price"] * 3 // 2
        if not cost:
            return False
        if limit["rare"] and not limit["rare"] >> cat["rarity"] & 1:
            return False
        if limit["min"] and cost < limit["min"] or limit["max"] and cost > limit["max"]:
            return False
        if limit["group"]:
            kind, names = self.stage_db.data["limit_groups"][str(limit["group"])]
            return (cat["forms"][0]["name"] in names) == (kind != 2)
        return True

    @staticmethod
    def power(form, abilities, enemy):
        attack = tough = 1
        for number, (trait, stronger, tougher) in HUNTERS.items():
            if number in abilities and enemy["trait"] >> trait & 1:
                attack *= stronger
                tough *= tougher

        target = form["trait"] & enemy["trait"]
        if target:
            plain = 0 if target & TREASURE_TRAITS else 1
            for number, times in STRONGER.items():
                if number in abilities:
                    attack *= times[plain]
            for number, times in TOUGHER.items():
                if number in abilities:
                    tough *= times[plain]
        elif ONLY_TARGET in abilities:
            attack = 0

        crit = abilities[CRIT][0] / 100 if CRIT in abilities else 0
        if enemy["trait"] >> METAL & 1:
            attack *= 2 * crit + (0.5 if METAL_KILLER in abilities else 0)
        else:
            attack *= 1 + crit
        return attack, tough

    def score(self, cat_id, form_id, level, enemies, threats):
        cat = self.cat_db.cats[cat_id]
        form = cat["forms"][form_id]
        abilities = {number: values for number, values in form["abilities"]}
        multiplier = self.cat_db.level_multiplier(cat_id, max(1, min(level, cat["max_level"])))
        hp = form["hp"] * multiplier
        dps = sum(form["atk"]) * multiplier * FPS / form["freq"]
        seconds = max(MIN_CD, form["cd"] - CD_REDUCTION) / FPS
        cost = form["price"] * 3 // 2

        damage = control = wall = 0
        for number, weight in enemies:
            enemy = self.enemy_db.enemies[number]
            attack, tough = self.power(form, abilities, enemy)
            reach = 1 if form["range"] > enemy["range"] else 0.45
            damage += weight * dps * attack * reach
            wall += weight * hp * tough
            if form["trait"] & enemy["trait"]:
                for ability, (_, useful, immune) in CONTROLS.items():
                    if ability in abilities and not enemy["immunity"] >> immune & 1:
                        control += weight * useful * reach * self.uptime(ability, abilities[ability], form)

        safe = 1
        for immune, weight in threats:
            if form["immunity"] >> immune & 1:
                safe += 0.4 * weight
        patience = 1 / (1 + seconds / 200)
        if form["type"] & AREA:
            damage *= 1.3
        if SUICIDE in abilities:
            damage *= 0.1
        cheap = cost <= WALL_COST and seconds <= WALL_SECONDS
        return {
            "damage": damage * safe * patience,
            "control": control * safe * patience,
            "wall": wall * safe / (seconds + 2) / math.sqrt(cost) if cheap else 0,
        }

    @staticmethod
    def uptime(ability, values, form):
        chance = values[0] / 100
        if ability == 30:
            return chance * 0.5
        return chance * min(1, values[-1] / form["freq"])

    def recommend(self, index, star, owned=None):
        stage = self.stage_db.stages[index]
        star = max(1, min(star, len(self.stage_db.stars(index))))
        limit = self.stage_db.limit_of(stage, star)
        enemies = self.enemies(index, star)
        threats = {}
        for number, weight in enemies:
            kinds = {THREATS[ability] for ability, _ in self.enemy_db.enemies[number]["abilities"] if ability in THREATS}
            for immune in kinds:
                threats[immune] = threats.get(immune, 0) + weight
        threats = sorted(threats.items())

        if owned is None:
            owned = {i: [len(cat["forms"]), 30] for i, cat in enumerate(self.cat_db.cats)}
        scores = []
        for cat_id in sorted(owned):
            form, level = owned[cat_id]
            if self.allowed(limit, cat_id):
                scores.append((cat_id, form - 1, level, self.score(cat_id, form - 1, level, enemies, threats)))

        used, team = set(), []
        for key, title, count in TEAM:
            rows = [row for row in scores if row[0] not in used and row[3][key] > 0]
            rows.sort(key=lambda row: (-row[3][key], row[0]))
            picked = []
            for cat_id, form_id, level, _ in rows[:count]:
                used.add(cat_id)
                picked.append({
                    "place": (cat_id, form_id),
                    "name": self.cat_db.cats[cat_id]["forms"][form_id]["name"],
                    "level": min(level, self.cat_db.cats[cat_id]["max_level"]),
                    "reasons": self.reasons(key, cat_id, form_id, enemies, threats),
                })
            team.append({"role": title, "cats": picked})
        return team

    def reasons(self, key, cat_id, form_id, enemies, threats):
        form = self.cat_db.cats[cat_id]["forms"][form_id]
        abilities = {number: values for number, values in form["abilities"]}
        traits = self.cat_db.data["traits"]
        every = 0
        for number, _ in enemies:
            every |= self.enemy_db.enemies[number]["trait"]
        result = []

        targets = "、".join(pick_names(form["trait"] & every, traits))
        if targets:
            words = {"damage": {25: "善於攻擊", 28: "超大傷害", 29: "極度傷害"}, "wall": {25: "善於攻擊", 26: "很耐打", 27: "超耐打"}}
            if key == "control":
                words = {number: values[0] for number, values in CONTROLS.items()}
            else:
                words = words[key]
            found = [word for number, word in words.items() if number in abilities]
            if found:
                result.append(f"對{targets}：{'、'.join(found)}")
        hunted = [traits[HUNTERS[n][0]] for n in HUNTERS if n in abilities and every >> HUNTERS[n][0] & 1]
        if hunted:
            result.append("專門對付" + "、".join(hunted))
        if every >> METAL & 1 and CRIT in abilities:
            result.append(f"{abilities[CRIT][0]}% 會心一擊，打得動鋼鐵敵人")

        main, _ = max(enemies, key=lambda pair: (pair[1], -pair[0]))
        main = self.enemy_db.enemies[main]
        if key != "wall" and form["range"] > main["range"]:
            result.append(f"射程 {form['range']}，比{main['name']}的 {main['range']} 遠")
        immunes = [self.cat_db.data["immunes"][i] for i, _ in threats if form["immunity"] >> i & 1]
        if immunes:
            result.append("不怕" + "、".join(immunes))
        if key == "wall":
            seconds = max(MIN_CD, form["cd"] - CD_REDUCTION) / FPS
            result.append(f"{form['price'] * 3 // 2} 元、{round(seconds, 1):g} 秒就能再生產")
        if not result:
            result.append("攻擊力高")
        return result
