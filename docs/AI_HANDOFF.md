# M1 核心交接 · 2026-12-10

目標標籤 `m1-review-1`。實作提交 `faf668d`。本里程碑的入口是指令列預覽。網頁確認與匯出在 M2。

## 核心及資料來源

- 已對照工單種子、AOI 的產品設定與文件問答的規格書。沿用星禾試製、RING-042 星禾精密定位環與 BUSH-018 星禾耐磨導套，客戶沿用科衡傳動工業與遠杉自動化。
- 三種單據各有三種版面。每張產生文字 PDF、含透視／旋轉／陰影／壓縮的 JPG，以及記錄印出值與異常位置的 JSON。samples 收錄九組。資料集同一原單的兩種格式分別計分與檢查重複，避免跨格式誤報。
- 檢查碼依財政部現行可被 5 整除及第七碼 7 的規則。產生器以三個固定前綴選取有效檢查碼。已讀取財政部公開資料 BGMOPEN1.csv 的 1,716,810 筆，以三個統編及四個名稱精確比對，命中 0 筆。這項查驗限於取得的營業登記快照，不涵蓋未來配賦。故意錯號另行產生。[財政部說明](https://www.fia.gov.tw/singlehtml/3?cntId=c4d9cff38c8642ef8872774ee9987283) · [全國營業稅籍登記資料集](https://data.gov.tw/dataset/9400)
- Windows／Python 3.12.0。新 venv 實際執行 FastAPI OpenAPI、openpyxl 記憶體寫檔、Pillow 畫圖、Anthropic 本機 SDK 物件初始化、PDF 文字讀取、RapidOCR 推論。Smart App Control 下本批依賴可執行。第一次使用非嵌入的 CID 字型時，PDF 文字層讀出錯字，已換成內嵌 Noto Sans TC 子集並測試中文字及框。字型子集取自 Google Fonts 的 ofl/notosanstc，授權在 assets/OFL.txt。
- 各欄位保留值、信心、狀態、中文原因、頁碼與左上原點的 0–1 框。PDF 文字層讀取信心設 1，OCR 採引擎分數。欄位、表頭及相對位置驅動抽取，辨識端只讀輸入檔。計分端另讀 JSON，列序自 0 起。OCR 文字有簡繁正規化，無法辨認的欄位留空。
- 首輪照片評測出現錯綠的總計與數量。已在缺少運算元時將總計列為黃，乘積不符時金額標紅、數量和單價請人工確認，另補回歸測試。

## 開發目錄驗證

- `python -m pytest`：29 passed in 4.76s。涵蓋新 seed 的 15 張 PDF、五種埋錯、逐條規則、四捨五入、統編正反例、來源框、配置錯誤、錯綠清單、以 cp1252 啟動子程序的評測與預覽。
- `PYTHONIOENCODING=cp1252` 執行 `python -m entry.evaluate`，退出 0。seed 4218 共 63 組。PDF 整張全對 63/63，照片 26/63；兩組分別標紅 26/26，錯綠各 0。PDF 中位數／P95 為 28.7／39.1 ms，照片為 1141.5／1849.0 ms。逐欄及清單在 docs/metrics.md。
- `python -m entry.evaluate --seed 114 --count 15 --root data/other --output data/other.md`，退出 0。PDF 15/15 與照片 7/15 整張全對，各標紅 6/6，各錯綠 0。
- Claude API 呼叫 0 次。Claude 模式評測未執行。沒有產生付費模式報告。

## 限制與延後

- 固定測試集是合成單據，尚未驗證客戶實際掃描品質與其他版面。低信心及規則不符都需要人確認。固定集照片的統編正確率 47/63，單號 49/63。即使兩個測試集的錯綠格數皆為零，其他輸入仍可能漏標。
- 暫無網頁或伺服器。人工確認、上傳、匯出、Claude 模式、完整一鍵啟動、截圖與 Windows／Ubuntu CI 在 M2。正式工單串接為選配，未驗證。等待 Claude Code 依驗收提示詞獨立審核。

## 乾淨 clone 驗證

以 `git clone --no-local` 複製實作提交，在沒有 venv 的副本依 README 建立 Python 3.12 venv 並安裝 requirements.txt。設 PYTHONIOENCODING=cp1252 後執行以下三項。

1. `python scripts/demo.py --check` 退出 0，預覽發票單號 YZ10080468，第一列顯示「數量×單價與金額差 120 元」。
2. `python -m pytest` 得 29 passed in 7.29s。
3. `python -m entry.evaluate --output data/clone-metrics.md` 退出 0。逐行比對 docs/metrics.md，僅兩個時間列有差異。PDF 處理時間中位數 26.4 ms，P95 38.7 ms。照片處理時間中位數 1149.3 ms，P95 1572.3 ms。

## M1 初驗修正 · 2026-12-10

對應 m1-review-1 驗收報告五項待修，交付標籤 m1-review-2。Claude API 呼叫 0 次。

1. 三個交易對象的虛構統編現列於 config/master.toml。檢查碼有效時接著比對對象；回歸測試覆蓋客戶、供應商及手改首碼的案例。產生器會借用另一個虛構對象的有效統編並記入 errors，九組展示單據中的 doc-007 即為此例。
2. 依正規化後的標籤接受「訂單號」、「統一号」並定位相鄰值。原版 doc-000.jpg 的兩格均空白；本次用真實照片回歸確認單號 PO82347890 與統編 00000011，另以第二頁不同位置的模擬文字框核對來源框。
3. 缺少統編或料號顯示黃色「未讀到…，請對照原單輸入」，只對讀出的字串進行檢查碼及料號主檔核對。
4. CLI 對格式不支援、檔案遺失、損毀、空白、沒有可辨識欄位等情況顯示中文並退出 2。測試以子程序驗證文字檔、損壞的 PDF／JPG 與全白 PNG。
5. PDF 與 JPG 使用相同的半透明斜向印記。PDF 使用帶遮罩的圖層，印記不進文字層；照片能讀出的「非正式單據」先從文字框排除，保留同一行的欄位。已重生 samples，PDF 在 Git 明確標為二進位。

### 重跑結果

Windows、Python 3.12.0。專案 venv 執行 `python -m pytest` 得 `41 passed in 7.68s`。以 `PYTHONIOENCODING=cp1252` 執行 `python -m entry.evaluate`，exit 0，重生 docs/metrics.md。新種子指令 `python -m entry.evaluate --seed 8731 --count 18 --root data/r2-8731 --output data/r2-8731.md`，exit 0。

| 種子／輸入 | 整張全對 | 故意錯誤標紅 | 錯綠格數 |
|---|---:|---:|---:|
| 4218 PDF | 63/63（100%） | 31/31（100%） | 0 |
| 4218 照片 | 44/63（69.8%） | 28/31（90.3%） | 0 |
| 8731 PDF | 18/18（100%） | 8/8（100%） | 0 |
| 8731 照片 | 13/18（72.2%） | 6/8（75%） | 0 |

固定集照片的單號、統編均為 63/63。逐筆追查未標紅的故意錯誤：固定集 doc-004、016、040，新種子 doc-004、016 都是首列異常料號未讀出，呈黃色提示人工輸入。以 doc-004 原始 OCR 行核對，仍有品名、單價、數量與金額，沒有料號文字框。新報告反映「缺值」與「讀到規則錯誤」的區別。數字僅適用於上述合成單據。

乾淨 clone 以實作提交 b2d417f 建立新 venv，依 README 安裝 requirements.txt；執行 python scripts/demo.py --check 退出 0，python -m pytest 得 41 passed in 10.40s。另實際查看 doc-007 的照片與 PDF 轉繪圖，兩者均可見斜印，PDF 的文字層沒有浮水印文字。該張 JPG 的統編 00000011 保留原值並標紅，原因為「統一編號與主檔的禾弦試製供料所不符」。
