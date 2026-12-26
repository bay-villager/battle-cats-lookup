import json
from pathlib import Path

DRAWS = 100


def show_chance(percent):
    digits = 2 if percent >= 1 else 4
    return f"{round(percent, digits):g}%"


class GachaDatabase:
    def __init__(self, path=None):
        path = path or Path(__file__).with_name("gacha.json")
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))

    def chances(self, cat_id):
        return [
            (self.data["pools"][pool], percent)
            for pool, percent in self.data["chances"].get(str(cat_id), [])
        ]

    @staticmethod
    def many_draws(percent):
        return (1 - (1 - percent / 100) ** DRAWS) * 100

    def lines(self, cat_id, limit=4):
        chances = self.chances(cat_id)
        result = [
            f"{name}：{show_chance(percent)}（抽 {DRAWS} 次約 {self.many_draws(percent):.0f}% 會中）"
            for name, percent in chances[:limit]
        ]
        if len(chances) > limit:
            result.append(f"還有 {len(chances) - limit} 個轉蛋池也抽得到")
        obtain = self.data["obtain"].get(str(cat_id))
        if not chances:
            result.append("轉蛋抽不到")
        if obtain:
            result.append("取得方法：" + obtain)
        return result
