from .common import EN_FIELDS

MESSAGES = {
    "missing": (
        "未讀到{name}，請對照原單輸入",
        "Missing {name}. Check the original and enter the value.",
    ),
    "uncertain": ("辨識信心偏低", "Low recognition confidence. Check the original."),
    "ok": ("已讀取，通過適用檢查", "Passed all applicable checks."),
    "ocr_id": (
        "請對照原單核對稅籍編號",
        "Check the Tax ID against the photo. Letters and digits can look alike.",
    ),
    "optional": ("選填", "Optional field."),
    "integer": ("請確認非負整數金額或數量", "Enter a non-negative whole number."),
    "usd": (
        "請確認美元金額至小數點後兩位",
        "Enter a non-negative USD amount with two decimal places.",
    ),
    "partner": ("對象不在主檔", "Partner not found in the master file."),
    "checksum": ("統一編號檢查碼不符", "Invalid tax ID checksum."),
    "tax_partner": (
        "統一編號與主檔的{party}不符",
        "Tax ID does not match the record for {party}.",
    ),
    "unknown_partner": (
        "對象未確認，請核對統一編號",
        "Check the tax ID for this unverified partner.",
    ),
    "blank_id": ("稅籍編號不可僅含空白", "Tax ID cannot contain only spaces."),
    "invoice": ("發票號碼格式不符", "Invalid invoice number format."),
    "duplicate": ("同一對象的單號重複", "Duplicate document number for this partner."),
    "date": (
        "日期無效或超出合理範圍",
        "Invalid date or date outside the allowed range.",
    ),
    "item": ("料號不在主檔", "Item not found in the master file."),
    "description": (
        "品名與料號主檔不符",
        "Description does not match the item record.",
    ),
    "operands": (
        "明細乘積不符，請核對原單",
        "Check quantity and unit price against the original.",
    ),
    "line_delta": (
        "數量×單價與金額差 {delta} 元",
        "Quantity × unit price differs from the line amount by {delta}.",
    ),
    "subtotal": (
        "明細加總與小計不符或明細不完整",
        "Line amounts do not add up to the subtotal or a line is incomplete.",
    ),
    "tax": (
        "稅額與設定稅率四捨五入結果不符",
        "Tax differs from the rounded amount at the configured rate.",
    ),
    "incomplete": (
        "小計或稅額缺漏，總計無法核對",
        "Cannot verify the total without both subtotal and tax.",
    ),
    "total": ("小計加稅額與總計不符", "Subtotal plus tax does not match the total."),
    "kind": ("單據種類不符", "Unsupported document type."),
    "verified": ("已對照原單", "Checked against original"),
    "pending": ("待檢查", "Pending review"),
    "credentials": (
        "未設定 Claude 憑證，目前使用離線模式",
        "Claude credentials unavailable. Using offline mode.",
    ),
    "ocr": ("照片 OCR 無法載入（{error}）。", "Photo OCR could not load ({error})."),
    "config": (
        "設定檔讀取失敗，請檢查 master.toml 與 rules.toml 的欄位及範圍。",
        "Check the master file and rules.toml settings.",
    ),
    "unresolved": (
        "仍有未處理欄位或缺少明細，無法確認入帳。",
        "Resolve all flagged fields and provide at least one line item before confirming.",
    ),
    "note": (
        "保留規則不符的值必須填寫註記。",
        "Add a note to keep a value that failed a check.",
    ),
    "required": (
        "請先對照原單輸入缺少的值。",
        "Enter the missing value from the original first.",
    ),
    "field": ("找不到此欄位。", "Field not found."),
    "mapping": (
        "CSV 對應或編碼無法使用，請檢查 config/export.toml。",
        "Check the column mapping and encoding in config/export.toml.",
    ),
    "export_format": ("不支援此匯出格式。", "Unsupported export format."),
    "unconfirmed": (
        "僅能匯出已確認入帳的單據。",
        "Confirm the document before exporting.",
    ),
    "schema": (
        "Claude 回傳的欄位無法讀取。",
        "Could not read the fields returned by Claude.",
    ),
    "truncated": (
        "Claude 回傳不完整，請縮短單據後再試。",
        "Claude returned an incomplete response. Try a shorter document.",
    ),
    "refusal": (
        "Claude 拒絕辨識這張單據，請改用離線模式。",
        "Claude declined this document. Use offline mode.",
    ),
    "request": (
        "Claude 未能完成請求，請稍後再試。",
        "Claude could not complete the request. Try again later.",
    ),
    "network": (
        "無法連線至 Claude，請檢查網路。",
        "Cannot reach Claude. Check your network.",
    ),
    "rate": (
        "Claude 已達速率限制，請稍後再試。",
        "Claude rate limit reached. Try again later.",
    ),
    "auth": (
        "Claude 認證或授權失敗，請檢查 Console 憑證。",
        "Claude authentication failed. Check your credentials.",
    ),
    "page": ("找不到此頁。", "Page not found."),
    "size": ("單檔不可超過 10 MiB。", "File exceeds the 10 MiB limit."),
    "format": (
        "不支援此格式，請提供 PDF、JPG 或 PNG。",
        "Upload a PDF, JPG or PNG file.",
    ),
    "sample": ("找不到範例。", "Sample not found."),
    "conflict": (
        "單據已入帳或被更新，請重新開啟。",
        "Document already confirmed or updated. Reopen it.",
    ),
    "gone": (
        "單據不存在或已隨服務重新啟動清除。",
        "Document not found. Records are cleared on restart.",
    ),
    "empty": (
        "未辨識到表頭或明細，請提供清晰照片或有文字層的 PDF。",
        "No header or line items detected. Try a clearer photo or a text PDF.",
    ),
    "invalid": (
        "無法讀取單據，請確認檔案完整且未加密。",
        "Cannot read the document. Check for damage or encryption.",
    ),
    "extension": (
        "副檔名與實際影像格式不符。",
        "File extension does not match the image format.",
    ),
    "dimensions": ("PDF 頁面尺寸無效。", "Invalid PDF page dimensions."),
    "pages": ("PDF 需為 1 至 5 頁。", "PDFs must contain 1 to 5 pages."),
}


def text(code, locale="zh", **params):
    if "name" in params and locale == "en":
        params["name"] = EN_FIELDS[params["name"]]
    return MESSAGES[code][locale == "en"].format(**params)


def render(reasons, locale="zh", currency="TWD"):
    parts = []
    for reason in reasons:
        params = reason["params"].copy()
        if reason["code"] == "line_delta":
            if locale == "en":
                params["delta"] = ("$" if currency == "USD" else "NT$") + params[
                    "delta"
                ]
            elif currency == "USD":
                params["delta"] = "US$" + params["delta"]
        parts.append(text(reason["code"], locale, **params))
    return (" " if locale == "en" else "；").join(parts)


class LocalizedError(ValueError):
    def __init__(self, code, status=422, **params):
        self.code = code
        self.params = params
        self.status = status
        super().__init__(text(code, **params))
