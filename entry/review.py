from dataclasses import dataclass, field
from time import monotonic
from uuid import uuid4
from .check import check
from .common import config, KINDS, EN_KINDS, EN_FIELDS
from .messages import LocalizedError, render, text
from .extract import english_date
from .evaluate import flatten


class ReviewError(LocalizedError):
    pass


@dataclass
class Document:
    name: str
    mode: str
    pages: list
    fields: dict
    rows: list
    id: str = field(default_factory=lambda: uuid4().hex)
    opened: float = field(default_factory=monotonic)
    seconds: int | None = None
    version: int = 0
    notes: dict = field(default_factory=dict)
    locale: str = "zh"

    def cells(self):
        return flatten(self.fields, self.rows)

    def identity(self):
        return tuple(self.fields[k]["value"] for k in ("對象", "單號"))

    def validate(self, seen):
        if self.seconds is not None:
            return
        check(self.fields, self.rows, *config(locale=self.locale), set(seen))
        kind = self.fields["種類"]
        if kind["value"] and kind["value"] not in (
            EN_KINDS if self.locale == "en" else KINDS
        ):
            kind.update(
                status="red",
                reason=text("kind", self.locale),
                reasons=[dict(code="kind", params={})],
            )
        for key, cell in self.cells().items():
            signature = (cell["value"], cell["status"], cell["reason"])
            if key in self.notes and self.notes[key][0] != signature:
                del self.notes[key]
            cell["handled"] = key in self.notes
            cell["note"] = self.notes[key][1] if cell["handled"] else ""

    def counts(self):
        pending = [c["status"] for c in self.cells().values() if not c.get("handled")]
        return pending.count("yellow"), pending.count("red")

    def summary(self):
        yellow, red = self.counts()
        return dict(
            id=self.id,
            name=self.name,
            mode=self.mode,
            kind=self.fields["種類"]["value"],
            party=self.identity()[0],
            number=self.identity()[1],
            yellow=yellow,
            red=red,
            seconds=self.seconds,
            version=self.version,
            pages=len(self.pages),
        )

    def detail(self, lang=None):
        lang = lang or self.locale
        currency = "USD" if self.locale == "en" else "TWD"

        def localized(group):
            return {
                key: dict(
                    cell,
                    label=EN_FIELDS[key] if lang == "en" else key,
                    reason=render(cell["reasons"], lang, currency),
                )
                for key, cell in group.items()
            }

        return dict(
            **self.summary(),
            fields=localized(self.fields),
            rows=[localized(row) for row in self.rows]
        )

    def update(self, key, action, value, note, seen):
        cell = self.cells().get(key)
        if cell is None:
            raise ReviewError("field")
        if action == "edit":
            value = value.strip()
            if self.locale == "en" and key == "日期":
                value = english_date(value)
            cell["value"] = value
            cell.pop("ocr", None)
            cell["confidence"] = 1.0
            # A changed operand can invalidate an acknowledgement elsewhere.
            self.notes.clear()
        else:
            self.validate(seen)
            if not cell["value"]:
                raise ReviewError("required")
            if cell["status"] == "red" and not note.strip():
                raise ReviewError("note")
            self.notes[key] = (
                (cell["value"], cell["status"], cell["reason"]),
                note.strip() or text("verified", self.locale),
            )
        self.version += 1
        self.validate(seen)

    def confirm(self, seen):
        self.validate(seen)
        if any(self.counts()) or not self.rows:
            raise ReviewError("unresolved")
        self.seconds = round(monotonic() - self.opened)
        self.version += 1
