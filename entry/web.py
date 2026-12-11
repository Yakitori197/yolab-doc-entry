import io
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Literal

import pdfplumber
from PIL import Image
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import claude
from .messages import LocalizedError, text
from .common import EN_KINDS, ROOT
from .export import export
from .extract import extract
from .read import words, OCRUnavailable
from .review import Document, ReviewError

# PDFium is not thread-safe when previews are rendered concurrently.
PDF_RENDER_LOCK = Lock()
LIMIT = 10 * 1024**2
MIMES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
SAMPLES = {
    "order": ("doc-000.pdf", "客戶訂單"),
    "delivery": ("doc-004.jpg", "供應商送貨單"),
    "invoice": ("doc-002.pdf", "發票"),
}


EN_SAMPLES = {
    "order": ("doc-000.pdf", EN_KINDS[0]),
    "delivery": ("doc-001.jpg", EN_KINDS[1]),
    "invoice": ("doc-002.pdf", EN_KINDS[2]),
}
Language = Literal["zh", "en"]


def samples(lang):
    if lang == "en":
        return ROOT / "samples/en", EN_SAMPLES
    return ROOT / "samples", SAMPLES


class Change(BaseModel):
    version: int
    key: str
    action: Literal["edit", "accept"]
    value: str = Field(default="", max_length=256)
    note: str = Field(default="", max_length=500)


class Version(BaseModel):
    version: int


def jpeg(im):
    im = im.convert("RGB")
    im.thumbnail((2000, 2300))
    stream = io.BytesIO()
    im.save(stream, "JPEG", quality=88)
    return stream.getvalue()


def ingest(path, name, mode, locale="zh"):
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            with PDF_RENDER_LOCK, pdfplumber.open(path) as pdf:
                if not 1 <= len(pdf.pages) <= 5:
                    raise ReviewError("pages")
                previews = []
                for page in pdf.pages:
                    if page.width <= 0 or page.height <= 0:
                        raise ReviewError("dimensions")
                    previews.append(
                        jpeg(
                            page.to_image(
                                resolution=min(
                                    144, 144000 / max(page.width, page.height)
                                )
                            ).original
                        )
                    )
        else:
            with Image.open(path) as im:
                if Image.MIME.get(im.format) != MIMES[suffix]:
                    raise ReviewError("extension")
                previews = [jpeg(im)]
        if mode == "claude":
            fields, rows, _ = claude.recognize(path, MIMES[suffix], locale)
        else:
            fields, rows = extract(words(path), locale)
    except LocalizedError:
        raise
    except OCRUnavailable as exc:
        raise ReviewError("ocr", error=type(exc.__cause__).__name__) from None
    except Exception:
        raise ReviewError("invalid") from None
    if not rows or not any(c["value"] for c in fields.values()):
        raise ReviewError("empty")
    return Document(name, mode, previews, fields, rows, locale=locale)


def create_app():
    app = FastAPI(docs_url=None, redoc_url=None)
    docs = {}

    def seen(doc):
        keys = set()
        before = True
        for other in docs.values():
            if other is doc:
                before = False
            elif before or other.seconds is not None:
                keys.add(other.identity())
        return keys

    def document(key):
        if key not in docs:
            raise ReviewError("gone", status=404)
        doc = docs[key]
        doc.validate(seen(doc))
        return doc

    def editable(key, version):
        doc = document(key)
        if doc.seconds is not None or doc.version != version:
            raise ReviewError("conflict", status=409)
        return doc

    @app.exception_handler(LocalizedError)
    async def review_error(request, err):
        from fastapi.responses import JSONResponse

        lang = request.query_params.get("lang", "zh")
        return JSONResponse(
            {
                "code": err.code,
                "params": err.params,
                "detail": text(err.code, lang, **err.params),
            },
            status_code=err.status,
        )

    @app.get("/")
    async def home():
        return FileResponse(ROOT / "static/index.html")

    @app.get("/api/options")
    async def options(lang: Language = "zh"):
        return {
            "claude": claude.available(),
            "samples": [
                {"id": k, "name": v[1], "file": v[0]}
                for k, v in samples(lang)[1].items()
            ],
        }

    @app.get("/api/samples/{key}/thumb")
    async def thumbnail(key: str, lang: Language = "zh"):
        root, catalog = samples(lang)
        if key not in catalog:
            raise ReviewError("sample", status=404)
        return FileResponse((root / catalog[key][0]).with_suffix(".jpg"))

    async def add(path, name, mode, lang):
        doc = await run_in_threadpool(ingest, path, name, mode, lang)
        docs[doc.id] = doc
        return document(doc.id).detail(lang)

    @app.post("/api/samples/{key}")
    async def sample(
        key: str, mode: Literal["offline", "claude"] = "offline", lang: Language = "zh"
    ):
        root, catalog = samples(lang)
        if key not in catalog:
            raise ReviewError("sample", status=404)
        name = catalog[key][0]
        return await add(root / name, name, mode, lang)

    @app.post("/api/upload")
    async def upload(
        request: Request,
        name: str,
        mode: Literal["offline", "claude"] = "offline",
        lang: Language = "zh",
    ):
        name = Path(name.replace(chr(92), "/")).name
        suffix = Path(name).suffix.lower()
        if suffix not in MIMES:
            raise ReviewError("format")
        if mode == "claude" and not claude.available():
            raise ReviewError("credentials")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / ("upload" + suffix)
            size = 0
            with path.open("wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > LIMIT:
                        raise ReviewError("size", status=413)
                    f.write(chunk)
            return await add(path, name, mode, lang)

    @app.get("/api/docs")
    async def listing():
        return [document(k).summary() for k in reversed(docs)]

    @app.get("/api/docs/{key}")
    async def detail(key: str, lang: Language = "zh"):
        return document(key).detail(lang)

    @app.get("/api/docs/{key}/page/{number}")
    async def preview(key: str, number: int):
        doc = document(key)
        if not 1 <= number <= len(doc.pages):
            raise ReviewError("page", status=404)
        return Response(doc.pages[number - 1], media_type="image/jpeg")

    @app.post("/api/docs/{key}/field")
    async def change(key: str, body: Change, lang: Language = "zh"):
        doc = editable(key, body.version)
        doc.update(body.key, body.action, body.value, body.note, seen(doc))
        return doc.detail(lang)

    @app.post("/api/docs/{key}/confirm")
    async def confirm(key: str, body: Version, lang: Language = "zh"):
        doc = editable(key, body.version)
        doc.confirm(seen(doc))
        return doc.detail(lang)

    @app.get("/api/docs/{key}/export/{fmt}")
    async def download(key: str, fmt: str, lang: Language = "zh"):
        binary = export(document(key), fmt, locale=lang)
        mime = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if fmt == "xlsx"
            else "text/csv"
        )
        return Response(
            binary,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="entry-{key[:8]}.{fmt}"'
            },
        )

    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    return app
