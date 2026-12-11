from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Word:
    text: str
    page: int
    box: tuple
    score: float
    ocr: bool = False


class OCRUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def engine():
    try:
        from rapidocr_onnxruntime import RapidOCR

        return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    except (ImportError, OSError, RuntimeError) as exc:
        raise OCRUnavailable(f"照片 OCR 無法載入（{type(exc).__name__}）。") from exc


def words(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import pdfplumber

        result = []
        with pdfplumber.open(path) as pdf:
            for n, page in enumerate(pdf.pages, 1):
                for w in page.extract_words(x_tolerance=2):
                    box = (
                        w["x0"] / page.width,
                        w["top"] / page.height,
                        w["x1"] / page.width,
                        w["bottom"] / page.height,
                    )
                    result.append(Word(w["text"], n, box, 1.0))
        return result
    from PIL import Image
    import numpy as np

    with Image.open(path) as im:
        width, height = im.size
        result, _ = engine()(np.array(im.convert("RGB")))
    out = []
    for points, text, confidence in result or []:
        xs, ys = zip(*points)
        out.append(
            Word(
                text,
                1,
                (min(xs) / width, min(ys) / height, max(xs) / width, max(ys) / height),
                float(confidence),
                ocr=True,
            )
        )
    return out
