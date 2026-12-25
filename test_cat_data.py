import unittest

from cat_data import CatDatabase
from cat_images import enemy_image_path, image_path
from enemy_data import EnemyDatabase
from stage_data import StageDatabase

db = CatDatabase()
enemies = EnemyDatabase()
stages = StageDatabase(enemies.enemies)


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


if __name__ == "__main__":
    unittest.main()
