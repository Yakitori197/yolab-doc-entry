# 單據入帳實作計畫
## M1 核心
1. config/master.toml 沿用星禾試製工單主檔。確認統編檢核及展示號碼，固定九種組合與可換種子的資料。
2. scripts/make_samples.py 同時產生 PDF、翻拍 JPG 與獨立真值 JSON。印在單據上的錯誤必須原樣保留。
3. entry/read.py 回傳頁碼、標準化框、文字與信心。entry/extract.py 依標籤、表頭及相對位置配格。entry/check.py 對欄位附規則原因。
4. entry/evaluate.py 對固定測試集逐格比對。PDF、照片與重複歷史分開，列出每個錯綠欄位、漏列及處理時間。
5. 測試跨種子、主檔、算術、日期、缺值、重複及 cp1252。乾淨 clone 重跑後交 m1-review-1，由 Claude Code 獨立驗收。
## M2 展示
通過 M1 後再做 FastAPI 確認畫面、上傳、確認狀態與 Excel／可設定 CSV 匯出、Claude 模式、一鍵啟動、商標、截圖、雙平台 CI。付費評測需另行同意。
## 延後項目
工單草稿串接為 M2 選配。真實客戶單據、ERP 對接與地端模型需另案驗證。
