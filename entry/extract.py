import re
import unicodedata
from datetime import datetime

from .common import (
    EN_FIELDS,
    EN_KINDS,
    EN_NUMBERS,
    COLUMNS,
    HEADER,
    KINDS,
    NUMBER_LABELS,
    TOTALS,
)
from .read import Word
from .messages import text

# OCR commonly returns simplified Chinese for traditional glyphs.
SCRIPT = str.maketrans(
    "种类客户订单编号货应发票对统税额总计数价项号环导套传动工业远动试制",
    "種類客戶訂單編號貨應發票對統稅額總計數價項號環導套傳動工業遠動試製",
)


def normalized(s):
    return (
        unicodedata.normalize("NFKC", s).translate(SCRIPT).strip().strip(":：").strip()
    )


def field(word=None):
    return dict(
        value=normalized(word.text) if word else "",
        confidence=word.score if word else 0,
        page=word.page if word else None,
        box=word.box if word else None,
        status="yellow",
        reason=text("pending"),
    )


def lines(tokens):
    groups = []
    for w in sorted(tokens, key=lambda t: (t.page, (t.box[1] + t.box[3]) / 2)):
        cy = (w.box[1] + w.box[3]) / 2
        if groups:
            first = groups[-1][0]
            center = (first.box[1] + first.box[3]) / 2
            if first.page == w.page and abs(cy - center) < 0.55 * max(
                w.box[3] - w.box[1], first.box[3] - first.box[1]
            ):
                groups[-1].append(w)
                continue
        groups.append([w])
    return [sorted(g, key=lambda w: w.box[0]) for g in groups]


def english_date(value):
    try:
        return datetime.strptime(value, "%m/%d/%Y").date().isoformat()
    except ValueError:
        return value


def merged(words):
    return Word(
        " ".join(w.text for w in words),
        words[0].page,
        (
            min(w.box[0] for w in words),
            min(w.box[1] for w in words),
            max(w.box[2] for w in words),
            max(w.box[3] for w in words),
        ),
        min(w.score for w in words),
        words[0].ocr,
    )


EN_PHRASES = (
    *EN_KINDS,
    *EN_NUMBERS,
    *EN_FIELDS.values(),
    "Bill To",
    "Invoice Number",
    "PO No.",
    "Delivery Note No.",
    "Ship To",
    "Item Code",
)
EN_ALIASES = {name.lower().replace(" ", "").rstrip("."): name for name in EN_PHRASES}


def english_line(group):
    # PDFs split on spaces, while OCR may return a complete label or value.
    result = []
    i = 0
    while i < len(group):
        for end in range(min(i + 3, len(group)), i, -1):
            word = merged(group[i:end])
            key = normalized(word.text).lower().replace(" ", "").rstrip(".")
            if key in EN_ALIASES:
                result.append(
                    Word(EN_ALIASES[key], word.page, word.box, word.score, word.ocr)
                )
                i = end
                break
        else:
            result.append(group[i])
            i += 1
    return result


def extract(tokens, locale="zh"):
    english = locale == "en"
    fields = {k: field() for k in (*HEADER, *TOTALS)}
    rows = []
    labels = {k: k for k in ("日期", "對象", "統一編號", *TOTALS)}
    labels.update(
        {"稅": "稅額", "統編": "統一編號", "統一號": "統一編號", "訂單號": "單號"}
    )
    labels.update(dict.fromkeys(NUMBER_LABELS, "單號"))
    kinds = EN_KINDS if english else KINDS
    column_names = {k: k for k in COLUMNS}
    if english:
        labels = {EN_FIELDS[k].lower(): k for k in (*HEADER, *TOTALS)}
        labels.update(
            dict.fromkeys(("bill to", "ship to", "supplier", "customer"), "對象")
        )
        labels.update(
            dict.fromkeys(
                (
                    "invoice no.",
                    "invoice number",
                    "po number",
                    "po no.",
                    "delivery no.",
                    "delivery note no.",
                ),
                "單號",
            )
        )
        labels["tax"] = "稅額"
        column_names = {EN_FIELDS[k].lower(): k for k in COLUMNS}
        column_names.update({"item code": "料號", "quantity": "數量"})
    columns = {}
    page = None
    # A stamp can share a line with real values. Remove only its own word.
    content = (
        w for w in tokens if "非正式單據" not in normalized(w.text).replace("据", "據")
    )
    photo = False
    for group in lines(content):
        if group[0].page != page:
            page = group[0].page
            columns = {}
        if english:
            photo = photo or group[0].ocr
            group = english_line(group)
        texts = [normalized(w.text) for w in group]
        if english:
            texts = [t.lower() for t in texts]
        headers = {
            column_names[k]: w.box[0] for k, w in zip(texts, group) if k in column_names
        }
        if len(headers) >= 3:
            columns = headers
            continue
        matched = False
        for i, (key, w) in enumerate(zip(texts, group)):
            if normalized(w.text) in kinds:
                fields["種類"] = field(w)
                matched = True
            for label, dest in labels.items():
                if key == label:
                    if english:
                        end = i + 1
                        while end < len(group) and texts[end] not in labels:
                            end += 1
                        fields[dest] = field(
                            merged(group[i + 1 : end]) if end > i + 1 else None
                        )
                    else:
                        fields[dest] = field(
                            group[i + 1]
                            if i + 1 < len(group) and texts[i + 1] not in labels
                            else None
                        )
                elif key.startswith(label + ":"):
                    fields[dest] = field(
                        Word(
                            normalized(w.text)[len(label) + 1 :], w.page, w.box, w.score
                        )
                    )
                else:
                    continue
                matched = True
                if dest in TOTALS:
                    columns = {}
                break
        if matched or not columns:
            continue
        row = {k: field() for k in COLUMNS}
        for w in group:
            k = min(columns, key=lambda key: abs(w.box[0] - columns[key]))
            if row[k]["value"]:
                if english and k == "品名":
                    prior = row[k]
                    row[k] = field(
                        merged(
                            [
                                Word(
                                    prior["value"],
                                    prior["page"],
                                    prior["box"],
                                    prior["confidence"],
                                ),
                                w,
                            ]
                        )
                    )
                    continue
                row[k]["confidence"] = 0
                row[k]["value"] += normalized(w.text)
            else:
                row[k] = field(w)
        rows.append(row)
    if english:
        if photo:
            fields["統一編號"]["ocr"] = True
            # OCR frequently loses the space after the demo company prefix.
            party = fields["對象"]
            party["value"] = re.sub(r"^Demo(?=[A-Z])", "Demo ", party["value"])
        fields["日期"]["value"] = english_date(fields["日期"]["value"])
        for group, keys in [
            (fields, TOTALS),
            *((row, ("單價", "金額")) for row in rows),
        ]:
            for key in keys:
                value = group[key]["value"]
                if re.fullmatch(
                    r"\$?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.\d{2}", value
                ):
                    group[key]["value"] = value.lstrip("$").replace(",", "")
    return fields, rows
