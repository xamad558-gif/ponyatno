"""Иконки приложения для установки на домашний экран (НФТ-2, Д-58).

Палитра — из `src/shared/styles.css`: чернильно-синий фон, тёплый светлый знак.
Буква «П» набрана засечным шрифтом, как логотип в шапке приложения.

Запуск:  python3 web/scripts/make_icons.py
Файлы кладутся в `web/public/` и попадают в сборку как есть.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BLUE = (31, 58, 95)  # --blue  #1f3a5f
CREAM = (246, 242, 234)  # --bg    #f6f2ea
RUST = (181, 86, 42)  # --accent #b5562a

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
PUBLIC = Path(__file__).resolve().parent.parent / "public"


def icon(size: int, *, maskable: bool = False) -> Image.Image:
    """Квадратная иконка с буквой «П».

    У maskable-иконки знак занимает меньшую долю: система может обрезать
    иконку до круга, и всё важное должно лежать внутри центральных 80 %.
    """
    img = Image.new("RGB", (size, size), BLUE)
    draw = ImageDraw.Draw(img)

    share = 0.46 if maskable else 0.60
    font = ImageFont.truetype(FONT, int(size * share))
    box = draw.textbbox((0, 0), "П", font=font)
    draw.text(
        ((size - box[2] - box[0]) / 2, (size - box[3] - box[1]) / 2),
        "П",
        font=font,
        fill=CREAM,
    )

    if not maskable:  # тонкая черта акцентного цвета под знаком
        y = int(size * 0.80)
        draw.rectangle(
            [int(size * 0.30), y, int(size * 0.70), y + max(2, size // 64)],
            fill=RUST,
        )
    return img


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="12" fill="#1f3a5f"/>
  <text x="32" y="45" text-anchor="middle" fill="#f6f2ea"
        font-family="Georgia, 'Times New Roman', serif" font-size="40" font-weight="700">П</text>
</svg>
"""

if __name__ == "__main__":
    PUBLIC.mkdir(exist_ok=True)
    icon(192).save(PUBLIC / "icon-192.png")
    icon(512).save(PUBLIC / "icon-512.png")
    icon(512, maskable=True).save(PUBLIC / "icon-maskable-512.png")
    icon(180).save(PUBLIC / "apple-touch-icon.png")
    (PUBLIC / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    for f in sorted(PUBLIC.iterdir()):
        print(f.name, f.stat().st_size, "байт")
