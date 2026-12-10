<img src="static/yolab-logo.png" alt="YoLab" width="64">

# YoLab 單據入帳
上傳單據後辨識欄位，標出需要人工確認的內容。M1 交付離線辨識核心，可用指令檢查客戶訂單、送貨單與發票。人工確認畫面、Excel 與 ERP 匯出排在 M2。

**虛構單據、固定測試集**共 63 張原單，每張各有文字 PDF 與模擬翻拍照片。PDF 整張全對 63/63，照片 44/63。故意錯誤的 31 格中，PDF 標紅 31 格，照片標紅 28 格；另有 3 格照片未讀到料號，列為黃色請人工輸入。兩種格式錯了卻標綠的欄位數均為 0。照片的單號與統編各讀對 63/63。[完整評測](docs/metrics.md)

## 啟動 M1 離線預覽
使用 Python 3.12，在儲存庫根目錄執行。首次安裝需要網路。

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe scripts/demo.py --check
```

Linux 的直譯器路徑為 `.venv/bin/python`。預覽會列出範例發票的逐格狀態與原因。也可在指令末尾指定自己的 PDF 或 JPG 路徑。

## 重跑
以下指令使用已啟用的專案 venv。換種子時可另指定輸出目錄。

```text
python scripts/make_samples.py --root data/examples --seed 114 --count 15
python -m pytest
python -m entry.evaluate
python -m entry.evaluate --seed 114 --count 15 --root data/other --output data/other.md
```

評測使用虛構單據、固定測試集。詳見[逐欄正確率、漏標清單與處理時間](docs/metrics.md)。合成照片與實際拍攝環境有差異，數字僅反映這批樣本。單據、統編與發票號碼均為虛構，禁止作為交易憑證。展示統編依財政部現行檢核邏輯產生。Claude 模式評測：未執行。後續 Claude 模式會傳送影像到 Anthropic API，導入前須確認資料政策，亦可規劃地端模型。工單串接：未驗證。

可依需求客製單據版型、ERP／會計系統匯入格式、主檔與檢查規則、LINE 拍照上傳及地端模型。

## 技術與授權
pdfplumber 讀 PDF 文字層，RapidOCR 讀照片。純 Python 規則共用主檔，檢核金額、日期、統編、重複單號。辨識介面接收單據檔案；評測程式另行載入 JSON 真值。程式採 MIT 授權。內附 Noto Sans TC 字型子集採 SIL Open Font License，見 assets/OFL.txt。YoLab 商標用於作品識別。

**English.** A local document-entry demo for a fictional metalworking shop. Milestone 1 extracts fields from purchase orders, delivery notes and invoices, flags inconsistent entries, and reports accuracy separately for text PDFs and simulated phone photos.
