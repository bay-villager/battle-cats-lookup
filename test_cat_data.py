import json
import tempfile
import unittest
from pathlib import Path

from account import AccountError, Accounts, make_code, read_code
from advise import Advisor
from cat_data import CatDatabase
from cat_images import enemy_image_path, image_path
from enemy_data import EnemyDatabase
from gacha_data import GachaDatabase
from rank_data import CAT_STATS, ENEMY_STATS, Ranking
from stage_data import StageDatabase
from update_data import convert_gacha

db = CatDatabase()
enemies = EnemyDatabase()
stages = StageDatabase(enemies.enemies)
ranking = Ranking(db, enemies, stages)
gacha = GachaDatabase()
advisor = Advisor(db, enemies, stages)


class TestCatData(unittest.TestCase):
    def test_basic_cat_hp(self):
        for level, hp in [(1, 250), (10, 700), (20, 1200), (100, 4200)]:
            self.assertEqual(db.stats(0, 0, level)["hp"], hp)

    def test_basic_cat_level_20(self):
        stats = db.stats(0, 0, 20)
        self.assertEqual((stats["attack"], stats["dps"]), (95, 77))
        self.assertEqual((stats["range"], stats["speed"], stats["kb"]), (140, 10, 3))
        self.assertEqual(stats["cost"], 75)
        self.assertEqual(db.stats(0, 2, 20)["attack"], 192)

    def test_level_limit(self):
        self.assertEqual(db.stats(0, 0, 999)["level"], 110)
        self.assertEqual(db.stats(0, 0, 0)["level"], 1)

    def test_search(self):
        self.assertEqual(db.search("貓咪")[0], (0, 0))
        self.assertEqual(db.search(" 坦克貓 ")[0], (1, 0))
        self.assertEqual(db.search("ネコ")[0], (0, 0))
        self.assertEqual(db.search(""), [])

    def test_typo(self):
        self.assertIn((1, 0), db.search("坦克喵"))

    def test_every_cat(self):
        for cat_id, cat in enumerate(db.cats):
            for form_id in range(len(cat["forms"])):
                stats = db.stats(cat_id, form_id, 30)
                self.assertGreater(stats["hp"], 0)
                talents = stats["talents"]
                lines = stats["abilities"] + talents["normal"] + talents["super"]
                self.assertNotIn("{", "".join(lines))
                self.assertNotIn("$", "".join(lines))

    def test_no_talents(self):
        self.assertEqual(db.talents(0, 0), {"traits": [], "normal": [], "super": []})

    def test_talents(self):
        talents = db.talents(107, 2)
        self.assertEqual((len(talents["normal"]), len(talents["super"])), (5, 6))
        self.assertIn("成本減少 75→750 元（最高 Lv10）", talents["normal"])
        self.assertIn("新增屬性：不死生物", talents["super"])
        self.assertEqual(db.talents(11, 2)["traits"], ["不死生物"])

    def test_talent_adds_to_ability(self):
        self.assertIn("10→20% 打飛（最高 Lv10）", db.talents(22, 2)["normal"])

    def test_image_path(self):
        eggs = db.cats[656]["eggs"]
        paths = [image_path(656, form_id, eggs) for form_id in range(3)]
        self.assertEqual(paths, ["s/0/0.png", "s/1/1.png", "u/656/2.png"])
        self.assertEqual(image_path(0, 2, []), "u/0/2.png")


class TestEnemyData(unittest.TestCase):
    def test_doge(self):
        stats = enemies.stats(0, 100)
        self.assertEqual((stats["name"], stats["hp"], stats["attack"]), ("狗仔", 90, 8))
        self.assertEqual((stats["money"], stats["traits"]), (59, ["無屬性敵人"]))

    def test_percent(self):
        self.assertEqual(enemies.stats(0, 250)["hp"], 225)
        self.assertEqual(enemies.stats(0, 0)["percent"], 1)
        self.assertIn("惡魔盾 9000（擊退時恢復 50%）", enemies.stats(552, 200)["abilities"])
        self.assertIn("護盾 6000", enemies.stats(362, 200)["abilities"])

    def test_enemy_abilities(self):
        self.assertIn("100% 往前傳送 150 距離，持續 3.33 秒", enemies.stats(443, 100)["abilities"])
        self.assertIn("擊倒 4 秒後以 100% 體力復活（無限次）", enemies.stats(294, 100)["abilities"])
        self.assertEqual(enemies.stats(360, 100)["traits"], ["異星戰士（有星星）"])

    def test_enemy_search(self):
        self.assertEqual(enemies.search("狗仔")[0], (0,))
        self.assertEqual(enemies.search("わんこ")[0], (0,))
        self.assertEqual(len(enemies.search("")), len(enemies.enemies))

    def test_every_enemy(self):
        for enemy_id, enemy in enumerate(enemies.enemies):
            stats = enemies.stats(enemy_id, 100)
            self.assertTrue(stats["name"])
            self.assertGreater(stats["hp"], 0)
            self.assertEqual(len(stats["abilities"]), len(enemy["abilities"]))
            self.assertNotIn("{", "".join(stats["abilities"]))

    def test_enemy_image_path(self):
        self.assertEqual(enemy_image_path(5), "e/5/0.png")


class TestStageData(unittest.TestCase):
    def find(self, name, star=1):
        return stages.stats(stages.search(name)[0][0], star)

    def test_first_stage(self):
        stats = self.find("天搖地動")
        self.assertEqual((stats["map"], stats["group"]), ("傳說的開始", "傳奇關卡"))
        self.assertEqual((stats["hp"], stats["energy"], stats["max"]), (60000, 50, 7))
        line = stats["lines"][0]
        self.assertEqual((line["name"], line["percent"], line["count"]), ("狗仔", "200%", 50))
        self.assertEqual((line["start"], line["wait"]), ("0 秒", "2~6 秒"))

    def test_star(self):
        stats = self.find("天搖地動", 4)
        self.assertEqual(stats["lines"][0]["percent"], "600%")
        self.assertEqual(stats["limits"], ["只能用EX、稀有"])
        self.assertEqual(self.find("天搖地動", 99)["star"], 4)
        self.assertEqual(self.find("天搖地動", 0)["star"], 1)

    def test_world_chapters(self):
        self.assertEqual(self.find("台灣", 3)["lines"][0]["percent"], "400%")
        self.assertEqual(self.find("世界篇 月球 第2章")["stars"], [("第 2 章", 150)])

    def test_enemy_castle(self):
        stats = self.find("春風雲雨之館", 2)
        self.assertEqual(stats["hp"], 1080000)
        self.assertEqual((stats["lines"][0]["hp"], stats["lines"][0]["attack"]), (72000, 60000))

    def test_start_time(self):
        def start(frames, castle, damage=False):
            return stages.enemy_line([0, 1, frames, 0, 0, castle, 0, 0, 100, 100], 100, damage)["start"]

        self.assertEqual(start(300, 100), "10 秒")
        self.assertEqual(start(-300, 99), "達標後 10 秒")
        self.assertEqual(start(300, 99), "達標馬上")
        self.assertEqual(start(300, 50, damage=True), "10 秒")

    def test_chances(self):
        def chances(numbers, rand):
            return stages.chances({"drop": [[n, 0, 1] for n in numbers], "rand": rand})

        self.assertEqual(chances([10, 30, 100], 0), [10, 27, 63])
        self.assertEqual(chances([100, 30], 2), [100, 30])
        self.assertEqual(chances([1, 1, 1, 1], -3), [25] * 4)
        self.assertEqual(chances([500, 500], 0), [50, 50])

    def test_stage_search(self):
        self.assertEqual(len(stages.search("")), len(stages.maps))
        self.assertEqual(stages.stage_name(stages.search("傳說的開始")[1][0]), "恐怖再現")
        self.assertEqual(stages.stage_name(stages.search("台彎")[0][0]), "台灣")

    def test_every_stage(self):
        unknown = 0
        for index in range(len(stages.stages)):
            for star in range(1, len(stages.stars(index)) + 1):
                stats = stages.stats(index, star)
                self.assertTrue(stats["name"] and stats["map"] and stats["lines"])
                unknown += "未知的獎勵" in "".join(stats["rewards"])
        self.assertLess(unknown, 5)


class TestRanking(unittest.TestCase):
    def test_every_ranking_is_sorted(self):
        for high in (True, False):
            tables = [ranking.rank_cats(key, high, 30) for _, key, _ in CAT_STATS]
            tables += [ranking.rank_enemies(key, high) for _, key, _ in ENEMY_STATS]
            for rows in tables:
                values = [row["value"] for row in rows]
                self.assertEqual(len(rows), 100)
                self.assertEqual(values, sorted(values, reverse=high))

    def test_first_place(self):
        best = max(
            db.stats(cat_id, form_id, 30)["hp"]
            for cat_id in ranking.cats for form_id in range(len(db.cats[cat_id]["forms"]))
        )
        first = ranking.rank_cats("hp", True, 30)[0]
        self.assertEqual(first["value"], best)
        self.assertEqual(db.stats(*first["place"], 30)["hp"], best)

    def test_one_row_per_cat(self):
        rows = ranking.rank_cats("dps", True, 30, limit=9999)
        self.assertEqual(len({row["place"][0] for row in rows}), len(rows))
        self.assertEqual(len(rows), len(ranking.cats))

    def test_same_rank(self):
        rows = [{"value": value, "place": (i,)} for i, value in enumerate([5, 9, 5, 1])]
        rows = ranking.give_places(rows, True, 10)
        self.assertEqual([row["rank"] for row in rows], [1, 2, 2, 4])

    def test_filters(self):
        for row in ranking.rank_cats("hp", True, 30, rarity=2, trait="紅色敵人"):
            stats = db.stats(*row["place"], 30)
            self.assertEqual(stats["rarity"], "稀有")
            self.assertIn("紅色敵人", stats["traits"])
        for row in ranking.rank_enemies("hp", True, "惡魔"):
            self.assertIn("惡魔", enemies.stats(*row["place"], 100)["traits"])

    def test_not_ranked(self):
        self.assertFalse([i for i in ranking.cats if "」的精靈" in db.cats[i]["forms"][0]["name"]])
        self.assertNotIn("波動塔", [enemies.enemies[i]["name"] for i in ranking.walkers])


class TestGacha(unittest.TestCase):
    def test_chances(self):
        pools = [
            {"type": "rare", "tw_name": "測試", "group_rates": [0, 7000, 3000, 0, 0],
             "group_items": [[], [["unit", 1], ["unit", 1], ["unit", 2]], [["unit", 3]], [], []]},
            {"type": "event", "tw_name": "活動", "group_rates": [1000, 0, 9000, 1, 0, 0, 0, 0, 0, 0],
             "group_items": [[["unit", 3]], [["item", 5]], [], [], []]},
            {"type": "event", "tw_name": "沒有公布", "group_items": [[["unit", 4]], [], [], [], []]},
        ]
        data = convert_gacha(pools, [{"obtain": ""}, {"obtain": "送的"}])
        self.assertEqual(data["chances"]["1"], [[0, 46.666667]])
        self.assertEqual(data["chances"]["2"], [[0, 23.333333]])
        self.assertEqual(data["chances"]["3"], [[0, 30.0], [1, 10.0]])
        self.assertNotIn("4", data["chances"])
        self.assertEqual(data["obtain"], {"1": "送的"})

    def test_every_cat_has_a_line(self):
        for cat_id in range(len(db.cats)):
            self.assertTrue(gacha.lines(cat_id))
            for _, percent in gacha.chances(cat_id):
                self.assertTrue(0 < percent <= 100)

    def test_not_in_gacha(self):
        self.assertEqual(gacha.lines(db.search("覺醒姆特貓")[0][0])[0], "轉蛋抽不到")


class TestAccounts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "accounts.json"
        self.accounts = Accounts(db.cats, self.path)

    def test_register_and_login(self):
        self.accounts.register(" 小明 ", "abcd1")
        self.accounts.set_cat(0, 3, 20)
        self.accounts.set_cat(1, 1, 5)
        self.accounts.set_cat(1, 0, 5)
        other = Accounts(db.cats, self.path)
        with self.assertRaises(AccountError):
            other.login("小明", "wrong")
        self.assertIsNone(other.name)
        other.login("小明", "abcd1")
        self.assertEqual(other.cats, {0: [3, 20]})

    def test_password_is_not_saved(self):
        self.accounts.register("小明", "secret99")
        self.assertNotIn("secret99", self.path.read_text(encoding="utf-8"))

    def test_bad_register(self):
        self.accounts.register("小明", "abcd1")
        for name, password in (("小明", "abcd1"), ("", "abcd1"), ("小華", "123"), ("字" * 21, "abcd1")):
            with self.assertRaises(AccountError):
                self.accounts.register(name, password)

    def test_delete(self):
        self.accounts.register("小明", "abcd1")
        self.accounts.delete()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {})

    def test_code(self):
        cats = {0: [3, 20], 107: [2, 50]}
        self.assertEqual(read_code(make_code(cats), db.cats), cats)
        self.assertEqual(read_code(make_code({0: [9, 999]}), db.cats), {0: [3, 110]})
        for code in ("", "hello", "CAT1:@@@", make_code(cats)[:-5], make_code({99999: [1, 1]})):
            with self.assertRaises(AccountError):
                read_code(code, db.cats)


class TestAdvisor(unittest.TestCase):
    def test_only_owned_cats(self):
        owned = {i: [1, 20] for i in range(0, 60, 2)}
        for index in range(0, len(stages.stages), 200):
            for team in advisor.recommend(index, 1, owned):
                for cat in team["cats"]:
                    self.assertIn(cat["place"][0], owned)
                    self.assertEqual((cat["place"][1], cat["level"]), (0, 20))
                    self.assertTrue(cat["reasons"])
        self.assertFalse(any(team["cats"] for team in advisor.recommend(0, 1, {})))

    def test_no_repeat(self):
        for index in range(0, len(stages.stages), 200):
            places = [cat["place"][0] for team in advisor.recommend(index, 1) for cat in team["cats"]]
            self.assertEqual(len(places), len(set(places)))
            self.assertLessEqual(len(places), 10)

    def test_follows_limits(self):
        index = stages.search("天搖地動")[0][0]
        for team in advisor.recommend(index, 4):
            for cat in team["cats"]:
                self.assertIn(db.cats[cat["place"][0]]["rarity"], (1, 2))

    def test_strong_against_trait(self):
        red = {"trait": 1, "immunity": 0, "range": 0, "abilities": []}
        self.assertEqual(advisor.power({"trait": 1}, {28: []}, red), (4, 1))
        self.assertEqual(advisor.power({"trait": 2}, {28: []}, red), (1, 1))
        metal = red | {"trait": 8}
        self.assertEqual(advisor.power({"trait": 0}, {}, metal)[0], 0)
        self.assertEqual(advisor.power({"trait": 0}, {4: [50]}, metal)[0], 1)


if __name__ == "__main__":
    unittest.main()
