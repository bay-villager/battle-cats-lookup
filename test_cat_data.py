import unittest

from cat_data import CatDatabase
from cat_images import enemy_image_path, image_path
from enemy_data import EnemyDatabase

db = CatDatabase()
enemies = EnemyDatabase()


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


if __name__ == "__main__":
    unittest.main()
