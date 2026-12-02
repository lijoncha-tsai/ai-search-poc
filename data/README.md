# Data card

## 1. 概要

| 項目 | 內容 |
|---|---|
| 名稱 | `learn-docs-trilingual` v1 |
| 來源 | Microsoft Learn 文件（公開），CC BY 4.0 |
| 語言 | `en-us`、`ja-jp`、`zh-tw`，同一 slug 三語對齊 |
| 文件粒度 | 一篇文章 = 一個 `docid = <locale>/<slug>` |
| 正文處理 | HTML→純文字、去除導覽與樣板、**移除 `<pre>` 區塊程式碼（保留行內 `code`）**、正文截斷 4,000 字 |
| 版本固定 | `manifest.json` 記錄 `fetched_at`、逐篇 `sha256_html` / `sha256_content`、`snapshot_id` |
| 查詢集 | title（頁面標題）、keyword（頁面 h2/h3 主題）、natural_language（人工撰寫） |
| 相關性判定 | TREC `qrels.tsv`，分級：`rel=2` 同語系文件、`rel=1` 同 slug 其他語系 |

## 2. 來源與授權

- 內容來自 <https://learn.microsoft.com>，© Microsoft Corporation，CC BY 4.0。
- 授權、標註方式與再散布須知：見根目錄 [`DATA_LICENSE.md`](../DATA_LICENSE.md)。
- 本資料集與 Microsoft 無隸屬或背書關係。

## 3. 語料選取規則（v1）

- Slug 清單於 [`seeds/slugs.txt`](seeds/slugs.txt)：Azure AI Search 核心指南 +
  Azure AI Foundry agents 文件。
- 每個 slug 以三個語系各抓一次；**只把三語齊備的 slug 視為完整**，缺漏語系記錄於
  `manifest.json.missing`（`trilingual_slugs` 列出完整者）。
- 選取偏向「有正式中日譯本」的文章，因此**翻譯覆蓋偏誤不可避免**：未被翻譯的主題不會
  進入語料。此偏誤須在論文中揭露。

## 4. 檔案格式

### `corpus/docs.jsonl`（每行一篇語系文件）

| 欄位 | 說明 |
|---|---|
| `docid` | `<locale>/<slug>`，唯一識別 |
| `slug` | 與語系無關的目標識別（查詢以 slug 為目標） |
| `locale` | `en-us` / `ja-jp` / `zh-tw` |
| `url` | canonical URL（含語系前綴） |
| `title`, `description` | 頁面標題與描述 |
| `headings` | 最多 6 個 h2/h3（已濾除「必要條件／Next steps」等樣板） |
| `content` | 正文，截斷 4,000 字 |
| `ms_topic`, `updated_at` | 來源 metadata |
| `sha256_html`, `sha256_content` | 原始 HTML 與擷取後文字的雜湊 |
| `license` | `CC-BY-4.0` |

### `queries/*.jsonl`

`{qid, type, lang, query, slug, source}`；`type ∈ {title, keyword, natural_language}`。

### `qrels/qrels.tsv`（TREC）

```
<qid> 0 <locale>/<slug> <rel>
```

- `rel=2`：查詢語言與文件語系相同。
- `rel=1`：同一 slug 的其他語系版本。

**為何分級**：URL 正規化把 `/en-us/`、`/ja-jp/`、`/zh-tw/` 視為同一頁（二元命中用
`rel ≥ 1`）；分級另可單獨計算「同語系命中率」（`rel = 2`），用於量化跨語言檢索落差——
這正是 CJK 自然語言研究切口的量測基礎。

### `queries/splits.json`

固定 seed 42，依 `(type, lang)` 分層、以 qid 為單位 70/30 切 dev/test，任何人重跑得到
同一份切分。

## 5. 查詢集建構與限制

- **title**：直接取頁面 `<h1>`。與 BM25 天然高度吻合（標題即查詢），數字會偏樂觀；
  其價值在「字面查詢」這一端的基準線，而非絕對難度。
- **keyword**：取頁面 h2/h3 主題文字。屬「短查詢／主題詞」型態，非人工標註。
- **natural_language**：人工撰寫（`seeds/nl_queries.jsonl`），每題對應一個 slug。
  v1 僅 19 題，**不足以做統計推論**；擴充與雙人標註（RQ2, Cohen's κ）列為後續工作。
- 查詢與語料來自同一批頁面（標題、標題衍生的主題詞），存在**循環性**：這是自動化
  查詢集的固有偏誤，解讀時應與 NL 集合對照。
- 正文截斷 4,000 字可能使答案段落落在截斷之外；正式評測應以截斷後文件為準並揭露。
- `<pre>` 程式碼區塊已移除（原本約占 40% 文字，且多語 SDK 範例與查詢語言無關），
  行內 `code` 保留。若研究問題涉及程式碼檢索，此語料不適用。

## 6. 重現

```bash
make fetch    # 依 seeds 抓取、雜湊、寫 manifest（抓取時間會變，內容雜湊應穩定）
make qrels    # 由快照建查詢集與 qrels（完全離線、決定性）
make verify   # 對 live site 重新抓取比對雜湊；非 0 表示頁面已變動
```

評測**只讀快照**，不重抓。若 `make verify` 顯示漂移，代表 Microsoft 已更新頁面——
此時應保留舊快照（論文的資料版本）或以新快照建立 v2，兩者不可混用。

## 7. 與內部專案的關係

本資料集與任何公司內部知識庫、原始碼或客戶資料**完全無關**，可獨立釋出與引用。
內部評測（含匿名化結果）不在本 repo 內。
