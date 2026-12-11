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

## M2 Demo 交付 · 2026-12-10

M1 已由 Claude Code 複驗通過。M2 實作提交 6fda90c，交付標籤 m2-demo。完整操作與三張實際截圖在 README 和 docs/screenshots。

### 客戶操作與資料保存

- 首頁提供三張星禾試製範例及上傳入口。確認頁保留原始單據預覽、頁碼與可放大的定位框。黃紅格上方分別顯示尚待處理的數量。Tab 移到待處理欄位，Enter 確認；紅格須填寫註記。每張確認用時僅顯示在畫面。
- 人工修改觸發伺服器重新執行 M1 主檔、算術、日期與重複單號檢查；失效先前的人工確認。補入 ZINC-999 後實際顯示「料號不在主檔」。版本檢查拒絕舊畫面的更新，已入帳單據鎖定。未處理疑點仍在時，確認按鈕停用，API 也拒絕。
- 支援 PDF、JPG、PNG。API 串流限制 10 MiB、PDF 最多 5 頁，預覽轉繪與原檔解碼成功後才加入處理紀錄。辨識完即釋放上傳暫存，服務重新啟動後記錄清空。
- Excel 實檔驗證表頭、明細、註記與確認狀態。CSV 驗證設定順序、欄名、日期與 UTF-8 BOM，另測自訂欄序及 Big5。未確認時兩個匯出端點皆拒絕。

### Claude、費用與 CI

- 依官方文件使用 base64 圖片／PDF、output_config.format 的 JSON Schema、beta Messages 的伺服器端 fallback 與 SDK 憑證探索。模型預設 claude-opus-5-5，effort 預設 low。回傳值經相同規則檢查；模擬回應實測錯統編標紅、refusal、認證、限流及連線錯誤的中文訊息。[圖片輸入](https://platform.claude.com/docs/en/build-with-claude/vision) · [PDF](https://platform.claude.com/docs/en/build-with-claude/pdf-support) · [結構化輸出](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) · [fallback](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback) · [SDK README](https://github.com/anthropics/anthropic-sdk-python)
- 本機 SDK 偵測無憑證，隔離 Chrome 實測 Claude 按鈕停用並顯示指定說明。實際 Claude API 呼叫 0 次，完整付費評測未執行，未產生 docs/metrics-claude.md。僅執行 python -m entry.evaluate_claude 預估 63 張 PDF 與 63 張照片，共 126 次請求，粗估輸入 315,000、輸出 226,800 tokens；正式執行須先取得費用同意並加 --confirm-cost。
- GitHub Actions 配置 Windows 與 Ubuntu 執行 pytest 及離線評測，無付費呼叫；checkout/setup-python 皆使用 Node 24 的 v6。2026-12-10，Windows 與 Ubuntu 的兩個 job 均通過 pytest 與離線評測。[Offline document entry 執行紀錄](https://github.com/Yakitori197/yolab-doc-entry/actions/runs/48573654816)。[checkout](https://github.com/actions/checkout/blob/v6/action.yml) · [setup-python](https://github.com/actions/setup-python/blob/v6/action.yml)
- 真實單據版面與實拍品質未驗證，照片標籤別名只在合成單據驗證。工單草稿串接列為延後項目，未驗證。

### 開發目錄實測

- Windows、Python 3.12。python -m pytest：49 passed in 13.86s。以 PYTHONIOENCODING=cp1252 跑 python -m entry.evaluate，exit 0。固定 seed 4218 的 63 張原單，PDF 整張全對 63/63，31/31 標紅，錯綠 0；照片 44/63，28/31 標紅，錯綠 0。PDF 中位數／P95 為 31.5／41.1 ms，照片為 1037.6／1363.4 ms。README 計數與 docs/metrics.md 相符。
- 隔離 Chrome 實測發票數量與單價以 Tab／Enter 逐格確認，金額保留原值並註記後可入帳、下載 Excel 與 CSV。原單點欄位定位、放大與還原正常。上傳 JPG 後手動輸入 ZINC-999 立即顯示紅格；上傳 PDF 可核對，不支援副檔名顯示中文訊息。1024 與 375 像素均無水平溢位，未出現頁面 JavaScript 例外。

### 乾淨 clone 與最後複核

以 git clone --no-local 建立全新副本，執行 README 的 python scripts/demo.py，建立 venv、安裝 requirements.txt 並在 127.0.0.1:8767 就緒。以隔離 Chrome 重跑操作，紅格註記以 Enter 送出；重拍三張離線畫面。另實測超過 10 MiB、六頁 PDF 與損毀 JPG 各有中文提示，兩頁 PDF 於不同頁欄位間切換時原單會換頁並框選。按 Enter 後伺服器退出 0，埠已釋放。

乾淨副本 python -m pytest 得 49 passed in 13.60s。python -m entry.evaluate --output data/m2-rebuilt.md 退出 0，和正式報告逐行比對，只有兩個時間列不同。PDF 處理時間中位數 34.6 ms，P95 46.7 ms。照片處理時間中位數 1093.0 ms，P95 1571.2 ms。

## M3 英文版 · 2026-12-11

基準 HEAD `314cd24`，`m2-demo` 指向 `6fda90c`，兩者只差 README.md 與交接文件。交付標籤 `m3-english`，等待 Claude Code 本機獨立驗收。

### 完成內容

- 右上角中文／English 切換，網址 `?lang=en` 優先並記入 localStorage，首次無設定預設中文。上傳時依目前語言選擇抽取與主檔。中途切換只改顯示與匯出語言，原單資料及規則沿用建立時的語系。
- entry/messages.py 管理原因代碼、參數與雙語錯誤。沿用原欄位鍵、來源框與審核程序。英文主檔 config/master.en.toml 預設 8% sales tax，美元轉整數美分後計算，稅額四捨五入。Tax ID 選填，無檢查碼。
- entry/samples.py 支援 locale="en"，三種單據各兩種版面，兩種日期格式、文字 PDF、翻拍 JPG 和獨立 JSON。五類埋錯涵蓋乘積、小計、稅額、料號和日期。samples/en 收錄首頁使用的檔案與縮圖，取自種子 5150 的前三張。
- 英文抽取支援多字標籤、原單定位與日期正規化。Excel、ERP CSV 英文欄名取自 config/export.toml。README.en.md 附三張實拍介面截圖，CI 的 Windows 和 Ubuntu 工作新增英文離線評測。

### 本機驗證

Windows、Python 3.12.0、既有 venv。以下三個指令皆退出 0。

- `python -m pytest` 得 55 passed in 14.54s，包含既有 49 項與新增 6 項。新增測試涵蓋六版面 PDF 對真值、埋錯、日期、Tax ID、可調稅率、中英文原因、API 切換、兩種實檔匯出及 Claude 模擬回應。
- `python -m entry.evaluate`，種子 4218。與 314cd24 的 docs/metrics.md 逐行比較，只有兩行計時不同，保留原報告。本次中位數／P95 為 PDF 39.0／58.0 ms、照片 1016.7／1375.3 ms。
- `python -m entry.evaluate --locale en`，種子 5150。結果在 docs/metrics-en.md。中位數／P95 為 PDF 43.0／52.4 ms、照片 1086.9／1358.7 ms。中英文皆由程式逐格比對 JSON 真值。

| 語言與輸入 | 整張全對 | 故意錯誤標紅 | 錯綠格數 |
|---|---:|---:|---:|
| 中文 PDF | 63/63 | 31/31 | 0 |
| 中文照片 | 44/63 | 28/31 | 0 |
| 英文 PDF | 36/36 | 15/15 | 0 |
| 英文照片 | 31/36 | 15/15 | 0 |

- `python -m scripts.demo` 在原 venv 啟動，英文入口及三張範例清單回應正常，按 Enter 退出 0。隔離 Chrome 驗證預設中文、英文網址、記住選擇、切換後保留修改、三張範例、黃格與紅格註記、Enter 確認及兩種下載。375、768、1024 像素列表和核對頁無整頁水平溢位。
- 上傳 data/eval-en/doc-011.jpg，實測將 DEM0-2799 改為 DEMO-2799 並重新檢查。首輪照片有三個 Tax ID 的 O 被辨識成 0，故英文照片讀出的 Tax ID 請人工核對。最終照片 Tax ID 33/36、數量 165/167，其餘逐欄結果見英文報告。

### 費用、限制與延後

Claude API 實際呼叫 **0 次**，未執行 Claude 評測。英文提示詞與 JSON Schema 只測模擬回應。測試集全為虛構，真實客戶版型、實拍品質、特定 ERP 匯入與工單串接仍待另案驗證。M3 的 GitHub Actions 尚待推送後驗證。

## m3-review-1 · 2026-12-11

依 Claude Code 的 M3 英文版驗收報告第四節完成五項修正，基準 `m3-english`（`3a16e20`）。

- README.en.md 加上 YoLab 商標。介面沒有人工修改標記，沿用 en-photo-edit.png，說明改為對照照片核對 Tax ID。
- 中英文 Excel 的數量、單價、金額、小計、稅額與總計輸出為數值，金額格式 `#,##0.00`，整數數量格式 `0`。人工保留的非數字例外照原文輸出。CSV 維持原流程。
- 英文單據切回中文時翻譯核對標題，保留原始種類值。英文窄欄允許 Reviewed 整字換行。隔離 Chrome 實測 Delivery Note 顯示「送貨單核對」，原欄位仍為 Delivery Note。以 375、680、681、799、800、801、900、1120、1121、1440 px 核對已確認的數量格，Reviewed 均在同一行且未溢出。

Windows、Python 3.12.0、既有 venv。以下指令皆退出 0，Claude API 呼叫 0 次。

- `python -m pytest` 得 57 passed in 15.81s。新增參數化測試以 openpyxl 讀回中英文工作簿，檢查六欄型別、值及格式，並確認單號與料號維持文字。修正前兩個案例均重現字串型別。
- `python -m entry.evaluate` 與 `python -m entry.evaluate --locale en` 產出的報告和 m3-english 逐行比對，各僅兩行計時不同，保留兩份原報告。整張全對為中文 PDF 63/63、照片 44/63，英文 PDF 36/36、照片 31/36。故意錯誤標紅依序為 31/31、28/31、15/15、15/15，四組錯綠皆為 0。

已推送 `main` 與標籤 `m3-english`（`3a16e20`）、`m3-review-1`（`97a1615`）。修正提交 `97a1615` 在 main 的 Windows 與 Ubuntu 工作均通過 pytest、中文與英文離線評測。[GitHub Actions 執行紀錄](https://github.com/Yakitori197/yolab-doc-entry/actions/runs/48714761325)
