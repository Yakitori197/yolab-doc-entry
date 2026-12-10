import unicodedata

from .common import COLUMNS, HEADER, KINDS, NUMBER_LABELS, TOTALS
from .read import Word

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
        reason="待檢查",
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


def extract(tokens):
    fields = {k: field() for k in (*HEADER, *TOTALS)}
    rows = []
    labels = {k: k for k in ("日期", "對象", "統一編號", *TOTALS)}
    labels.update(
        {"稅": "稅額", "統編": "統一編號", "統一號": "統一編號", "訂單號": "單號"}
    )
    labels.update(dict.fromkeys(NUMBER_LABELS, "單號"))
    columns = {}
    page = None
    # A stamp can share a line with real values. Remove only its own word.
    content = (
        w for w in tokens if "非正式單據" not in normalized(w.text).replace("据", "據")
    )
    for group in lines(content):
        if group[0].page != page:
            page = group[0].page
            columns = {}
        texts = [normalized(w.text) for w in group]
        headers = {k: w.box[0] for k, w in zip(texts, group) if k in COLUMNS}
        if len(headers) >= 3:
            columns = headers
            continue
        matched = False
        for i, (key, w) in enumerate(zip(texts, group)):
            if key in KINDS:
                fields["種類"] = field(w)
                matched = True
            for label, dest in labels.items():
                if key == label:
                    fields[dest] = field(
                        group[i + 1]
                        if i + 1 < len(group) and texts[i + 1] not in labels
                        else None
                    )
                elif key.startswith(label + ":"):
                    fields[dest] = field(
                        Word(key[len(label) + 1 :], w.page, w.box, w.score)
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
                row[k]["confidence"] = 0
                row[k]["value"] += normalized(w.text)
            else:
                row[k] = field(w)
        rows.append(row)
    return fields, rows
