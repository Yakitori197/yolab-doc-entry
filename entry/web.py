import io
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Literal

import pdfplumber
from PIL import Image
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import claude
from .common import ROOT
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


def ingest(path, name, mode):
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            with PDF_RENDER_LOCK, pdfplumber.open(path) as pdf:
                if not 1 <= len(pdf.pages) <= 5:
                    raise ReviewError("PDF 需為 1 至 5 頁。")
                previews = []
                for page in pdf.pages:
                    if page.width <= 0 or page.height <= 0:
                        raise ReviewError("PDF 頁面尺寸無效。")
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
                    raise ReviewError("副檔名與實際影像格式不符。")
                previews = [jpeg(im)]
        if mode == "claude":
            fields, rows, _ = claude.recognize(path, MIMES[suffix])
        else:
            fields, rows = extract(words(path))
    except (ReviewError, claude.ClaudeError, OCRUnavailable) as exc:
        raise ReviewError(str(exc)) from None
    except Exception:
        raise ReviewError("無法讀取單據，請確認檔案完整且未加密。") from None
    if not rows or not any(c["value"] for c in fields.values()):
        raise ReviewError("未辨識到表頭或明細，請提供清晰照片或有文字層的 PDF。")
    return Document(name, mode, previews, fields, rows)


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
            raise HTTPException(404, "單據不存在或已隨服務重新啟動清除。")
        doc = docs[key]
        doc.validate(seen(doc))
        return doc

    def editable(key, version):
        doc = document(key)
        if doc.seconds is not None or doc.version != version:
            raise HTTPException(409, "單據已入帳或被更新，請重新開啟。")
        return doc

    @app.exception_handler(ReviewError)
    async def review_error(_, err):
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": str(err)}, status_code=422)

    @app.get("/")
    async def home():
        return FileResponse(ROOT / "static/index.html")

    @app.get("/api/options")
    async def options():
        return {
            "claude": claude.available(),
            "samples": [
                {"id": k, "name": v[1], "file": v[0]} for k, v in SAMPLES.items()
            ],
        }

    @app.get("/api/samples/{key}/thumb")
    async def thumbnail(key: str):
        if key not in SAMPLES:
            raise HTTPException(404, "找不到範例。")
        return FileResponse((ROOT / "samples" / SAMPLES[key][0]).with_suffix(".jpg"))

    async def add(path, name, mode):
        doc = await run_in_threadpool(ingest, path, name, mode)
        docs[doc.id] = doc
        return document(doc.id).detail()

    @app.post("/api/samples/{key}")
    async def sample(key: str, mode: Literal["offline", "claude"] = "offline"):
        if key not in SAMPLES:
            raise HTTPException(404, "找不到範例。")
        name = SAMPLES[key][0]
        return await add(ROOT / "samples" / name, name, mode)

    @app.post("/api/upload")
    async def upload(
        request: Request, name: str, mode: Literal["offline", "claude"] = "offline"
    ):
        name = Path(name.replace(chr(92), "/")).name
        suffix = Path(name).suffix.lower()
        if suffix not in MIMES:
            raise ReviewError("不支援此格式，請提供 PDF、JPG 或 PNG。")
        if mode == "claude" and not claude.available():
            raise ReviewError(claude.NO_CREDENTIAL)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / ("upload" + suffix)
            size = 0
            with path.open("wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > LIMIT:
                        raise HTTPException(413, "單檔不可超過 10 MiB。")
                    f.write(chunk)
            return await add(path, name, mode)

    @app.get("/api/docs")
    async def listing():
        return [document(k).summary() for k in reversed(docs)]

    @app.get("/api/docs/{key}")
    async def detail(key: str):
        return document(key).detail()

    @app.get("/api/docs/{key}/page/{number}")
    async def preview(key: str, number: int):
        doc = document(key)
        if not 1 <= number <= len(doc.pages):
            raise HTTPException(404, "找不到此頁。")
        return Response(doc.pages[number - 1], media_type="image/jpeg")

    @app.post("/api/docs/{key}/field")
    async def change(key: str, body: Change):
        doc = editable(key, body.version)
        doc.update(body.key, body.action, body.value, body.note, seen(doc))
        return doc.detail()

    @app.post("/api/docs/{key}/confirm")
    async def confirm(key: str, body: Version):
        doc = editable(key, body.version)
        doc.confirm(seen(doc))
        return doc.detail()

    @app.get("/api/docs/{key}/export/{fmt}")
    async def download(key: str, fmt: str):
        binary = export(document(key), fmt)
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
