import json
import random
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader

from .common import COLUMNS, KINDS, NUMBER_LABELS, TOTALS, config, tax, tax_id_ok


def make_record(i, rng, previous):
    m, rules = config()
    kind = i % 3
    number = ("PO", "DN", "YZ")[kind] + f"{rng.randrange(100000000):08d}"
    parties = m["suppliers" if kind == 1 else "customers"]
    party = rng.choice(parties)
    ids = m["tax_ids"]
    fields = dict(
        種類=KINDS[kind],
        單號=number,
        日期=str(date(2025, 1, 1) + timedelta(days=rng.randrange(360))),
        對象=party,
        統一編號=ids[party],
    )
    rows = []
    errors = []
    for j in range(rng.randint(1, 12)):
        code = rng.choice(list(m["products"]))
        qty, price = rng.randint(1, 90), rng.randint(8, 299)
        rows.append(
            dict(
                zip(
                    COLUMNS,
                    [code, m["products"][code], str(qty), str(price), str(qty * price)],
                )
            )
        )
    fault = i % 12
    if fault == 2:
        rows[0]["金額"] = str(int(rows[0]["金額"]) + 120)
        errors.append("0.金額")
    if fault == 4:
        rows[0]["料號"] = "ZINC-999"
        errors.append("0.料號")
    if fault == 6:
        fields["統一編號"] = next(
            ids[party][:-1] + str(n)
            for n in range(10)
            if not tax_id_ok(ids[party][:-1] + str(n))
        )
        errors.append("統一編號")
    if fault == 7:
        # A valid fixture ID assigned to a different trading partner.
        fields["統一編號"] = next(value for name, value in ids.items() if name != party)
        errors.append("統一編號")
    if fault == 8 and previous:
        for key in ("單號", "對象", "統一編號"):
            fields[key] = previous[i - 3]["fields"][key]
        errors.append("單號")
    subtotal = sum(int(row["金額"]) for row in rows)
    if fault == 10:
        subtotal += 25
        errors.append("小計")
    duty = tax(subtotal, rules["tax_rate"])
    fields.update(小計=str(subtotal), 稅額=str(duty), 總計=str(subtotal + duty))
    return dict(fields=fields, rows=rows, errors=errors, layout=i // 3 % 3)


def render(base, record, rng):
    fields, rows, layout = record["fields"], record["rows"], record["layout"]
    face = str(Path(__file__).resolve().parents[1] / "assets/doc-font.ttf")
    pdfmetrics.registerFont(TTFont("DocFont", face))
    pdf = Canvas(str(base.with_suffix(".pdf")), pagesize=(600, 680), invariant=1)
    photo = Image.new("RGB", (900, 1020), "white")
    draw = ImageDraw.Draw(photo)
    fonts = {}

    def label(x, y, value, size=13):
        if size not in fonts:
            fonts[size] = ImageFont.truetype(face, round(size * 1.5))
        pdf.setFont("DocFont", size)
        pdf.drawString(x, 680 - y, value)
        draw.text(
            (x * 1.5, y * 1.5), value, fill="#232323", font=fonts[size], anchor="ls"
        )

    def line(y):
        pdf.line(24, 680 - y, 575, 680 - y)
        draw.line((36, y * 1.5, 862, y * 1.5), fill="#82918b", width=1)

    label(24, 40, "星禾試製", 18)
    label((240, 420, 120)[layout], 75, fields["種類"], 24)
    keys = [
        ("單號", NUMBER_LABELS[KINDS.index(fields["種類"])]),
        ("日期", "日期"),
        ("對象", "對象"),
        ("統一編號", "統一編號"),
    ]
    if layout == 1:
        keys.reverse()
    for pos, (key, name) in enumerate(keys):
        x = 30 + (pos % 2) * 280
        y = 115 + pos // 2 * 35
        label(x, y, name)
        label(x + 86, y, fields[key])
    cols = [
        COLUMNS,
        ("品名", "料號", "單價", "數量", "金額"),
        ("料號", "品名", "金額", "單價", "數量"),
    ][layout]
    xs = [30, 164, 340, 429, 515]
    for j, k in enumerate(cols):
        label(xs[j], 200, k)
    line(207)
    for idx, row in enumerate(rows):
        y = 231 + idx * 23
        for j, k in enumerate(cols):
            label(xs[j], y, row[k], (12, 13, 14)[layout])
        if layout == 1 or (layout == 2 and idx % 2):
            line(y + 4)
    for idx, k in enumerate(TOTALS):
        label(354, 540 + idx * 25, k)
        label(480, 540 + idx * 25, fields[k])
    # Use one transparent image in both formats so the PDF text layer contains
    # only the original business fields, even under the diagonal imprint.
    stamp = Image.new("RGBA", (390, 70))
    stamp_draw = ImageDraw.Draw(stamp)
    stamp_draw.text(
        (195, 35),
        "範例／非正式單據",
        anchor="mm",
        font=ImageFont.truetype(face, 43),
        fill=(90, 111, 130, 44),
    )
    stamp = stamp.rotate(18, Image.Resampling.BICUBIC, expand=True)
    left, top = 48, 738
    photo.paste(stamp, (left, top), stamp)
    pdf.drawImage(
        ImageReader(stamp),
        left / 1.5,
        680 - (top + stamp.height) / 1.5,
        width=stamp.width / 1.5,
        height=stamp.height / 1.5,
        mask="auto",
    )
    pdf.save()
    photo = photo.transform(
        photo.size,
        Image.Transform.QUAD,
        (2, 3, 0, 1017, 899, 1020, 895, 0),
        Image.Resampling.BICUBIC,
        fillcolor="white",
    )
    photo = photo.rotate(
        rng.uniform(-0.7, 0.7), Image.Resampling.BICUBIC, fillcolor="white"
    )
    mask = (
        Image.linear_gradient("L").resize(photo.size).point(lambda v: round(v * 0.10))
    )
    photo = Image.composite(Image.new("RGB", photo.size, "#808080"), photo, mask)
    photo.filter(ImageFilter.GaussianBlur(rng.uniform(0.2, 0.55))).save(
        base.with_suffix(".jpg"), quality=rng.randint(74, 89)
    )


def generate(root, seed=4218, count=63):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    records = []
    bases = []
    for i in range(count):
        doc = make_record(i, rng, records)
        records.append(doc)
        base = root / f"doc-{i:03}"
        render(base, doc, rng)
        base.with_suffix(".json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        bases.append(base)
    return bases
