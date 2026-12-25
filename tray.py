import pystray
from PIL import Image, ImageDraw


def draw_cat():
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    line = "#3b2f2f"

    draw.polygon([(7, 34), (10, 3), (32, 18)], fill="white", outline=line, width=4)
    draw.polygon([(57, 34), (54, 3), (32, 18)], fill="white", outline=line, width=4)
    draw.ellipse((3, 12, 61, 61), fill="white", outline=line, width=4)
    draw.rectangle((21, 15, 43, 24), fill="white")

    draw.ellipse((17, 29, 26, 38), fill=line)
    draw.ellipse((38, 29, 47, 38), fill=line)
    draw.arc((22, 38, 32, 49), 0, 180, fill=line, width=3)
    draw.arc((32, 38, 42, 49), 0, 180, fill=line, width=3)
    return image


def create_tray(title, on_toggle, on_quit):
    menu = pystray.Menu(
        pystray.MenuItem("顯示／隱藏", lambda: on_toggle(), default=True),
        pystray.MenuItem("結束", lambda: on_quit()),
    )
    return pystray.Icon("battle_cats_lookup", draw_cat(), title, menu)
