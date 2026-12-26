# joyforest.tw SEO 維護

公開頁是靜態 HTML。標題、摘要、canonical、分享資訊和 JSON-LD 都在 HTML 的 head 裡。三個共用元件處理導覽、頁尾及聯絡入口。

## 新增或修改頁面

1. 在 `index.html`、`pages/`、`seo/` 或 `stories/` 編輯 HTML。填入專屬 title、description、單一 H1，以及貼合內容的 OG 標題和摘要。既有 Service、Article 或其他結構化資料請隨可見內容一起更新。
2. 主視覺使用有意義的圖片檔名、alt、實際尺寸，以及必要的圖片說明。產生器優先取第一個 hero 區塊裡的主圖或影片海報。共用主圖、無首圖、直式海報或需要不同構圖時，在 `seo-overrides.json` 用 route 設定 `ogSource`、`ogAlt`、`contain`，或指定專用的 1200×630 JPEG `ogImage`。有非標準 hero 時可指定 `heroImage`。
3. 正式路徑依檔案產生。根目錄與資料夾首頁使用尾斜線，單頁 .html 省略副檔名和尾斜線。特殊情況可設定 `canonical`，來源路徑與轉址目標請優先在 `_redirects` 管理。用 `noindex` 控制單頁索引，客戶展示區 `clients/` 依自己的維護規則管理。
4. 準備 Python 3.10+ 和 Pillow 後執行下列命令。若使用其他已安裝 Pillow 的 Python 路徑，可直接代換 `python3`。森林故事使用 `SEO_PYTHON=執行檔路徑 node scripts/build-activity-stories.mjs` 重建，最後會自動同步 SEO。

   ```sh
   python3 scripts/sync-seo.py
   python3 scripts/sync-seo.py --check
   python3 scripts/validate-seo.py
   ```

5. 一起提交 HTML、`seo-map.json`、`sitemap.xml` 和新增分享圖。檢查變更後以同一份提交發布，並驗證正式網域回應。

`seo-map.json` 的 `site` 是品牌與正式網域設定，`pages` 是產生的逐頁總表，包含檔案、route、title、description、canonical、heroImage、ogImage、ogSource、schemaType、noindex 和適用的轉址。社群圖檔名依圖像內容加版本，讓新圖能獨立抓取。舊共用圖檔繼續供以前的分享連結使用。

## 索引與轉址

- Sitemap 只列可索引的正式 canonical。森林故事總覽為 `/pages/stories`，原 `/stories/` 導往總覽，個別故事保留現行網址。
- 舊家庭聚餐、寶寶派對、攝影頁與舊活動方案依 `_redirects` 的既有服務合併策略處理。轉址檔的 canonical 重複是有意的，這些來源不列入 Sitemap。
- 404 使用 `noindex, nofollow`，搜尋引擎可讀取此頁。17 份客戶展示頁維持原本的 noindex。Cloudflare 產生的其他預覽網域是否可索引，須依各網域的實際回應頭另行核對。
- 案例文章呈現過去的活動紀錄。可預約的現行設備與項目請以設備、預約與使用提醒頁為準。

## 待補資料與效能

- TODO（森林故事總覽）目前首屏為文字，分享圖使用場地空拍。日後若新增首屏攝影作品，可另指定分享圖。
- TODO（LocalBusiness）待確認可公開的門牌和營業時間後再加進結構化資料。活動使用時段已有文字，與營業時間的用途不同。
- TODO（追蹤）已保留插入位置。啟用 GA4、GTM 或 Meta Pixel 需平台識別碼與確認後的同意設計。
- 首頁空拍 WebM 約 3.2 MiB，MP4 後備約 3.7 MiB，海報約 373 KiB。自動播放會增加行動網路負載，屬 LCP 追蹤重點。
- 森林故事有長篇相簿及影片。圖片有尺寸及延遲載入，仍應觀察大量解碼與第三方嵌入對 LCP、CLS、INP 的影響。實際表現需以 PageSpeed Insights 或 Search Console 使用者資料測量。
- LINE、Facebook 可能保留舊預覽。版本化 JPEG 可避免沿用同一張圖片的網址快取，分享頁自身的快取仍由各平台更新。平台預覽卡及 Google 收錄狀態應分開驗證。
