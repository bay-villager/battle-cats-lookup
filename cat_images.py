import io
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from cat_data import CatDatabase
from enemy_data import EnemyDatabase

BASE_URL = "https://raw.githubusercontent.com/battlecatsinfo/img/master/"

FOLDER = Path(__file__).with_name("images")

TIMEOUT = 10


def image_path(cat_id, form_id, eggs):
    if form_id < len(eggs):
        return f"s/{eggs[form_id]}/{form_id}.png"
    return f"u/{cat_id}/{form_id}.png"


def enemy_image_path(enemy_id):
    return f"e/{enemy_id}/0.png"


def open_image(data):
    return Image.open(io.BytesIO(data)).convert("RGBA")


def read_saved(path):
    try:
        return open_image((FOLDER / path).read_bytes())
    except (OSError, SyntaxError, ValueError):
        return None


def download(path):
    try:
        with urllib.request.urlopen(BASE_URL + path, timeout=TIMEOUT) as response:
            data = response.read()
        image = open_image(data)
    except (OSError, SyntaxError, ValueError):
        return None

    try:
        target = FOLDER / path
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_bytes(data)
        temporary.replace(target)
    except OSError:
        pass
    return image


def main():
    cat_paths = {
        image_path(cat_id, form_id, cat["eggs"])
        for cat_id, cat in enumerate(CatDatabase().cats)
        for form_id in range(len(cat["forms"]))
    }
    enemy_paths = {enemy_image_path(i) for i in range(len(EnemyDatabase().enemies))}
    paths = sorted(cat_paths | enemy_paths)
    missing = [path for path in paths if read_saved(path) is None]
    print(f"共 {len(paths)} 張圖片，要下載 {len(missing)} 張……")

    with ThreadPoolExecutor(8) as pool:
        failed = [path for path, image in zip(missing, pool.map(download, missing)) if image is None]
    print(f"完成！失敗 {len(failed)} 張")
    for path in failed:
        print("  " + path)


if __name__ == "__main__":
    main()
