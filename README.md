<img src="static/yolab-logo.png" alt="YoLab" width="64">

# YoLab 單據入帳

拍照或上傳訂單、送貨單、發票，系統抓出欄位並標記疑點，人工確認後匯出 Excel 或 ERP 匯入用 CSV。

| 對照原單，處理數量與金額差異 | 開啟範例、上傳與下載 |
| --- | --- |
| [![發票的黃紅欄位與原單定位框](docs/screenshots/review.png)](docs/screenshots/review.png) | [![單據列表及已確認單據的匯出操作](docs/screenshots/list.png)](docs/screenshots/list.png) |

**虛構單據、固定測試集**共 63 張原單，各有文字 PDF 與模擬翻拍照片。整張全對為 PDF 63/63、照片 44/63。故意錯誤標紅為 PDF 31/31、照片 28/31；其餘三張照片漏讀料號，標黃請人工輸入。錯了卻沒被標出來的欄位數為 PDF 0 格、照片 0 格。[逐欄正確率與處理時間](docs/metrics.md)

**可依需求客製**客戶單據版型、ERP／會計系統匯入格式、主檔與檢查規則、LINE 拍照上傳及地端模型。

**限制**：真實單據版面與實拍品質未驗證。照片標籤使用別名比對，目前只在合成單據上驗證過。上述數字僅代表這批虛構測試集；畫面的核對秒數只記錄這一次操作。展示公司、統編及發票號碼均為虛構。Claude 模式會把單據送到 Anthropic API，導入前應確認客戶資料政策，亦可規劃地端模型。Claude 模式實際 API 與工單串接均未驗證。

## 一鍵啟動

使用 Python 3.12，在 clone 的儲存庫根目錄執行。首次安裝需要網路。

```powershell
python scripts/demo.py
```

看到就緒訊息後開啟 [本機單據列表](http://127.0.0.1:8767)。按 Enter 或 Ctrl+C 結束。上傳檔在辨識過程暫存，核對資料及原單預覽僅留在本次服務的記憶體。

1. 點「發票」開啟含錯範例，點右側金額會在原單框出來源。按 Tab 移到下一個待處理欄位，按 Enter 核對黃格。紅格若須保留，填寫註記後確認。
2. 試開翻拍送貨單，把漏讀料號照原單輸入 `ZINC-999`，系統重跑主檔檢查並顯示「料號不在主檔」。修改值會清除該單先前的人工確認，避免沿用舊值的判斷。[實際畫面](docs/screenshots/photo-edit.png)
3. 完成全部待處理格後按「確認入帳」。已入帳單據鎖定，可下載含表頭、明細、確認狀態與註記的 Excel，或依 ERP 對應輸出 CSV。於 config/export.toml 調整欄位順序、欄名、日期格式、utf-8-sig 或 big5 編碼。

支援 PDF、JPG 與 PNG，每檔最多 10 MiB，PDF 最多 5 頁。離線 PDF 需要文字層，照片使用 RapidOCR。辨識保留頁碼與來源框，Claude 模式沒有來源框。

## Claude 與評測

離線模式不需憑證。要使用 Claude，請在自己的終端執行 `ant auth login` 或設定 `ANTHROPIC_API_KEY` 後啟動。官方 SDK 自動探索憑證。預設模型 `claude-opus-5-5`，可用 `YOLAB_ENTRY_MODEL` 覆寫，強度在 config/claude.toml 設定。費用由 Anthropic Console 計算。**Claude 模式評測：未執行。**

以下使用已啟用的專案 venv，Windows 也可將 python 換成 .venv/Scripts/python.exe，Linux 用 .venv/bin/python。

```powershell
python -m pytest
python -m entry.evaluate
python -m entry.evaluate --seed 8731 --count 18 --root data/other --output data/other.md
python -m entry.evaluate_claude
```

最後一個指令只預估用量。完整 Claude 評測共 126 次請求，須取得費用同意，再加 `--confirm-cost`。完成後才會產生 docs/metrics-claude.md，記錄日期、模型與實際 token 用量。兩種模式都用程式對照 JSON 真值。

## 技術與授權

FastAPI、原生 HTML/CSS/JavaScript、pdfplumber、RapidOCR、Anthropic Python SDK、openpyxl。程式採 MIT 授權；展示字型子集依 assets/OFL.txt 授權。GitHub Actions 已設定 Windows／Ubuntu 離線測試與評測，2026-12-10，Windows 與 Ubuntu 的兩個 job 均通過 pytest 與離線評測。[Offline document entry 執行紀錄](https://github.com/Yakitori197/yolab-doc-entry/actions/runs/48573654816)。

**English.** Review purchase orders, delivery notes and invoices side by side with their extracted fields. Corrections run through the same validation rules as OCR. Resolve every flagged field before exporting a confirmed document to Excel or a configurable ERP CSV.
