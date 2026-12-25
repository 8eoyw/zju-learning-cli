# zju-learning-cli

[简体中文](README.md) | 繁體中文

學在浙大（courses.zju.edu.cn）與智雲課堂（classroom.zju.edu.cn）的單檔命令列工具：同步課件、把智雲課堂的 PPT 截圖合併成 PDF（可去除重複截圖）、匯出課堂語音轉錄、查待辦。

它是 [PeiPei233/zju-learning-assistant](https://github.com/PeiPei233/zju-learning-assistant)（ZLA）的 CLI 移植版。ZLA 是很好用的桌面 GUI，但沒辦法寫進腳本、排程或讓 AI agent 呼叫；這個專案把它的 API 邏輯改寫成一個 Python 檔，補上增量同步、並行下載、PPT 去重，也修了幾個上游的邊界狀況。

- [Celechron](https://github.com/Celechron/Celechron)、[Anchorite-no/zju-skill-public](https://github.com/Anchorite-no/zju-skill-public)（GPL-3.0）：`zdbk` 的 CAS 換會話、成績、培養方案與選課端點參考它們整理的協議，程式碼自行以 Python 實作，沒有複製。
- [ADSR1042/Lazuli](https://github.com/ADSR1042/Lazuli)：教學班老師對應查老師評分的做法（`search.json` 索引、按 `<br>` 拆老師姓名完全比對）與「N 進 1」參考這個 zdbk 選課插件。
## 功能

| 指令 | 作用 |
| --- | --- |
| `zju login` | 設定學號，密碼存進系統憑證庫（macOS Keychain、Windows 認證管理員；其他系統走 [keyring](https://pypi.org/project/keyring/)） |
| `zju courses [--all]` | 課程列表（預設只列最新學年） |
| `zju sync [課程...]` | 增量同步課件到 `<輸出目錄>/<課程>/` |
| `zju todo` | 待辦事項，依截止時間排序（本地時區） |
| `zju activities [課程…] [--type forum homework …]` | 列出所有活動（課件、影片、作業、討論、網頁、連結、測驗），附狀態與截止時間 |
| `zju show <活動id> [--read]` | 活動詳情：說明、附件、完成條件；作業顯示自己的提交狀態，討論顯示帖數及自己的發帖／回帖紀錄；`--read` 下載附件並印出文字（docx/pptx/pdf/doc，貼圖標成 [圖]） |
| `zju forum list <討論id> [--mine] [--full]` / `forum read <topic>` | 列出討論帖（`--mine` 只列自己的發帖與回帖）／讀帖與回覆 |
| `zju forum post <討論id> --title … --body …` / `forum reply <topic> --body …` | 發帖／回帖，可 `--body-file`、`--attach` 附件 |
| `zju upload 檔案…` | 上傳檔案到學在浙大，印出 upload id |
| `zju submit <作業id> --file … [--body …] [--draft] [-y]` | 交作業；預設送出前確認，已截止會擋下 |
| `zju classroom search 關鍵字` | 在智雲課堂找課，取得 `course_id` |
| `zju classroom subs <course_id>` | 列出該課每一堂的 `sub_id` |
| `zju classroom day [日期] [--days N]` | 某天（或最近 N 天）自己的課，含追蹤中的課 |
| `zju classroom add\|rm <course_id>...` | 追蹤課表外的課（申請聽課核准的）。智雲的課表 API 只回自己選的班，追蹤後 `classroom day`、`ppt --days`、`transcript --days` 都會帶上，輸出資料夾為「課名 老師」避免和自己那班撞名。`rm` 課表本身的課（如選聽後不聽了）會記進 config 的 `ignored_courses`，`--days` 之後跳過；`add` 可恢復 |
| `zju classroom tracked` | 列出追蹤中與忽略的課 |
| `zju ppt --course <id> \| --days N [--dedup]` | 智雲 PPT 截圖 → `<課程>/智雲PPT/<堂>.pdf` |
| `zju transcript --course <id> \| --days N` | 語音轉錄 → `<課程>/轉錄/<堂>.txt\|srt\|md` |
| `zju zdbk grades [--scope abroad\|domestic] [--scale 5\|4.3] [--term 2025-2026-1]` | 本科教務網（zdbk）全部成績、各學期與總 GPA、主修 GPA、已獲學分，最後附四種口徑對照。`--scope abroad`（預設）：掛科後重修過的只算重修那次；`domestic`：浙大發本〔2022〕24號，重修每次都計入。`--scale 4.3`（預設，2022 級起出國用，換算照《浙江大學本科課程成績評定與管理辦法》）或 `5`。補考紀錄另外標示；本學期沒評教會提示 |
| `zju zdbk exams [--term 2026-2027-1] [--json]` | 期中、期末考試時間、地點與座位；預設只列還沒考的，指定學期時含已考完與沒排時間的課 |
| `zju zdbk plan [--major 名稱 --year 2024] [--list --college 學院] [--text]` | 培養方案：專業、學分、學位、核心課，完整 PDF 存到 `<輸出目錄>/zdbk/` |
| `zju zdbk xk context\|selected\|credits` | 自主選課：選課學期與頁籤／已選志願（已選上、待篩選、志願順序，附老師的查老師評分，`--gpa` 加查均績、`--compact` 精簡輸出）／選課學分 |
| `zju zdbk xk search\|sections 關鍵字 [--field kcdm\|jsxm…] [--available] [--teacher 教師] [--compact] [--all]` | 搜課／列教學班：時間、地點、考試時間、餘量／容量、待定人數與「N 進 1」；每位老師附[查老師](https://chalaoshi.de)評分與這門課的均績（查老師在牆外，要有代理；連不上只警告）。`--compact` 精簡文字／JSON 輸出（剝除 `queryModel`、`userModel` 等冗餘欄位）；`search` 達單頁上限會在 stderr 提醒截斷，`--all` 依 `kspage`/`jspage` 自動翻頁 |
| `zju zdbk xk select\|drop <教學班號> [--yes]`、`xk reorder <班號>…` | 選課、退選、排志願；預設送出前確認，只送一次並回查已選志願，結果不明不自動重送（紀錄在 `~/.config/zju-learning/zdbk_xk_journal.jsonl`） |
| `xk_cache.py dump\|filter` | 獨立離線選課快取腳本：`dump` 以單一 ZDBK 會話批次抓課程與教學班（可加 `--include-chalaoshi` 優先走 proxy 抓查老師 HTML 均績表）；`filter` 純離線 0 請求依學分、均績、校區、排除關鍵字與現有課表衝堂（含春夏＋單雙週）篩選並輸出精簡 Markdown 表 |
| `zju zdbk exchange [list\|show\|mine]` | 對外交流項目查詢（唯讀）：列出可看項目（名額、已申、派出、截止日期，支援 `--open`、`--year`、`--term`、`--region`、`--country`、`--kind`、`--json`）／查單一項目詳情（`show <項目代碼>`）／查本人申請與各級審核狀態（`mine`） |

## 安裝

需要 [uv](https://docs.astral.sh/uv/)。相依套件寫在檔頭（PEP 723），第一次執行時 uv 會自動安裝。

```bash
git clone https://github.com/8eoyw/zju-learning-cli.git
ln -s "$PWD/zju-learning-cli/zju.py" ~/.local/bin/zju   # 或直接 ./zju.py
zju login
```

沒有 uv 的話：`pip install requests img2pdf pillow keyring numpy`，再用 `python zju.py ...` 執行。

也可以不開終端機，直接雙擊登入腳本（每次都會清掉上一次的學號、密碼和 cookie，重新登入）：

- macOS：`zju_login.command`，在 Finder 雙擊會開一個終端機視窗。用 git clone 的可以直接雙擊；下載 zip 的會被 Gatekeeper 擋下，先執行一次 `chmod +x zju_login.command && xattr -c zju_login.command`。
- Windows：`zju_login.bat`，需要 Python 啟動器 `py -3.11`，並先用 pip 裝好上面的相依套件。

## 使用

```bash
zju sync --dry-run                 # 先看會下載什麼、總共多大
zju sync                           # 最新學年全部課程
zju sync 微积分 123456              # 指定課程（名稱片段或 id，id 用 zju courses 查）
zju sync --videos --max-size 0     # 連影音和大檔一起抓
zju sync -j 8                      # 並行數（預設 4）

zju classroom day --days 7
zju ppt --days 1 --dedup           # 今天所有課的 PPT，重複截圖只留最完整的一張
zju transcript --days 1 --format md

zju zdbk grades --term 2025-2026   # 某學年成績與 GPA（預設出國口徑、4.3 分制）
zju zdbk grades --scope domestic --scale 5
zju zdbk plan --text               # 本人培養方案，印出 PDF 全文
zju zdbk xk sections 信号与系统 --available --compact
zju zdbk xk select "(2026-2027-2)-XXXX-0000000-1"
python3 xk_cache.py dump --out courses.json --include-chalaoshi --proxy http://127.0.0.1:7897
python3 xk_cache.py filter --cache courses.json --credits 1.5 --min-gpa 4.2 --exclude 物联网,智联网 --against-selected selected.json
zju zdbk exchange list --open      # 目前開放報名的對外交流項目
zju zdbk exchange list --year 2025-2026 --country 日本 --kind 交换生
zju zdbk exchange show 20251278    # 單一交流項目詳情（適用對象、名額、通知連結）
zju zdbk exchange mine             # 本人的交流項目申請與審核進度
```

輸出目錄的優先順序：`--out` > 環境變數 `ZJU_OUT` > `~/.config/zju-learning/config.json` 的 `"out"` > `~/ZJU-Courses`。

排程範例（cron，每天 22:00）：

```cron
0 22 * * * ~/.local/bin/zju sync && ~/.local/bin/zju ppt --days 1 && ~/.local/bin/zju transcript --days 1
```

退出碼：`0` 成功；`1` 設定、登入或 API 錯誤；`2` 部分檔案或堂次失敗（其餘照常完成）。

## 跟 ZLA 的差異

- **增量同步**：以 `.zju_manifest.json` 記錄 upload id，而不是比對檔名和大小；老師換了新版（新 id）才會重抓。
- **下載完整性**：先寫 `.part-*`，核對 `Content-Length` 後才 rename；空檔、截斷、伺服器回的 HTML 錯誤頁都不會被記成已下載。
- **並行下載**：課件預設 4 檔同時，PPT 截圖 8 張同時；每條執行緒有自己的 session，共用 cookie jar。遇到 429/503 會照 `Retry-After` 退讓。
- **PPT 去重**（`--dedup`）：智雲是對投影畫面定時截圖，同一頁會因動畫逐步出現、老師邊講邊寫、翻回前面而被截很多次。一頁的筆畫若全都還在後面那頁（或之前留下的某頁）裡就刪掉，所以動畫只留跑完的那張、手寫只留寫完的那張，註記不會丟。用局部對比找筆畫，白底、黑底、底圖紋理、教學影片都適用；實測三堂課 73→68、81→48、176→99 頁，逐頁核對無誤刪。第二輪用感知雜湊（16×16 dHash）先篩、再逐格比對：同一畫面只差一塊彈出視窗或時鐘的截圖（含不相鄰的重複投影）併成一頁；標題差一個字、公式不同的頁不會被併。含 QR code 的畫面（簽到、教室桌面）一律丟掉。每份 PDF 旁會寫 `<堂>.pdf.pages.json`，記錄每頁對應的原始截圖與截圖時間（被併掉的時間也留著）。`--keep-images` 仍保留全部原圖。
- **PPT 等下課才抓**：上課中截圖還在增加，會先跳過（`[未下課]`）。之後每次執行都比對截圖張數，變多就重抓，舊版移到輸出目錄的 `.old/`；變少（智雲會刪舊資料）則保留本機較完整的那份。`--force` 不受限制。
- **預設直連**，連不上才改走系統 proxy；連線 timeout 6 秒，排程時不會卡死。只有冪等請求會自動重試，登入 POST 不會被重送。
- **學年判斷**：學校常常不把舊課程標成已結束（`is_closed`），因此改用 `academic_year_id` 找最新學年。
- **同名課程**（不同教學班）分開存放；同一課程裡的同名檔一律加上 id，命名不受 API 回傳順序影響。
- 預設跳過影音檔和 200MB 以上的檔案（通常是軟體安裝包、專題壓縮檔），`--dry-run` 會列出總大小。

修掉的上游邊界狀況：

- 智雲 `search-ppt` 不遵守 `per_page`：常常第 1 頁就回傳全部，下一頁再重複一次。ZLA 假設每頁最多 100 張，超過 100 頁的課會一直重試然後失敗；這裡改成依序去重。
- 轉錄 API 對「還沒有語音資料」回傳 `code=10002`，現在當成「無轉錄」處理，不再中止整批。
- **明文傳送登入憑證**：智雲 PPT 截圖網址是 `http://`，而 `.zju.edu.cn` 的 SSO cookie（包括 `iPlanetDirectoryPro`）沒有設 `Secure`，照常下載就會把登入憑證用明文送出。這裡把學校主機的網址升級成 HTTPS，而且所有 `http://` 請求都不帶 Cookie 和 Authorization。
- `courses.zju.edu.cn` 與 `identity.zju.edu.cn` 只支援 1024-bit DHE／靜態 RSA，OpenSSL 3 預設拒絕連線（`DH_KEY_TOO_SMALL`）。`SECLEVEL=1` 只套用在這兩台，其他主機維持預設的 TLS 設定。
- 智雲的 `_token` cookie 設在 `.zju.edu.cn` 父網域，而不是 `classroom.zju.edu.cn`。

## 附件下載來源

`sync` 對每個附件依優先序嘗試以下來源，採用第一個能回檔的：

1. `/api/uploads/reference/{rid}/blob`：常規下載
2. `/api/uploads/{id}/blob`：原始檔案
3. `/api/uploads/{id}/blob?refer_id={活動id}&refer_type=learning_activity`：reference 參數與官方網頁前端下載鈕送出的相同（`classroom` 活動用 `classroom_activity`、考試不帶）；部分活動的附件只有此來源提供，來源標記 `排程原檔`
4. `/api/uploads/reference/document/{rid}/url?preview=true`：預覽器轉出的 PDF（[Kcalb35/Tronclass-pdf-downloaderforChrome](https://github.com/Kcalb35/Tronclass-pdf-downloaderforChrome)、[fish-can/TronClass-PDF-Downloader](https://github.com/fish-can/TronClass-PDF-Downloader) 採用的方式）

**排程尚未開放的活動**（`is_started=false`）通常由來源 3 照常下載；若所有來源都回 403，該檔案標記 `[未開放]（開放時間）`，不算失敗，開放後下次 `sync` 會自動抓。

## 安全性

- 密碼只存在系統憑證庫。macOS 由系統 `security`、Windows 由 Python `getpass` 在終端機提示輸入，不會出現在命令列參數或 shell 歷史紀錄。也可以改用環境變數 `ZJU_USER` / `ZJU_PASS`。
- 登入時密碼先用 CAS 提供的公鑰加密再送出，跟網頁登入的做法相同。
- Session cookie 以 JSON（不是 pickle）快取在 `~/.config/zju-learning/cookies.json`；在 macOS／Linux 上檔案權限是 `0600`，目錄是 `0700`。快取位置可用環境變數 `ZJU_STATE_DIR` 覆寫。
- Cookie 只會透過 HTTPS 送往 `*.zju.edu.cn`，明文 `http://` 請求一律不帶。沒有任何遙測。
- TLS 驗證失敗會直接報錯，不會自動重試或改走 proxy，避免把中間人攻擊誤當成網路不穩。

## 免責聲明

在 macOS 和 Windows 上實測過；Linux 理論上可以使用，但沒有測試過。

僅供個人學習使用。課件的著作權屬於授課教師與學校，請勿散布下載的內容；使用時請遵守學校的相關規定，不要高頻或大量抓取。學校的 API 沒有公開文件，隨時可能改版。

## 致謝

- [PeiPei233/zju-learning-assistant](https://github.com/PeiPei233/zju-learning-assistant)（MIT）：登入流程、學在浙大與智雲課堂的 API 呼叫都移植自它的 `src-tauri/src/zju_assist.rs`。本專案沿用 MIT 授權並保留其版權聲明，見 [LICENSE](LICENSE)。
- [eWloYW8/ZJU-course-material-download](https://github.com/eWloYW8/ZJU-course-material-download)（MIT）、[Kcalb35/Tronclass-pdf-downloaderforChrome](https://github.com/Kcalb35/Tronclass-pdf-downloaderforChrome)、[fish-can/TronClass-PDF-Downloader](https://github.com/fish-can/TronClass-PDF-Downloader)、[xzzd-pro/xzzd-pro](https://github.com/xzzd-pro/xzzd-pro)：參考了關閉下載時的端點做法（沒有複製程式碼）。

## 授權

[MIT](LICENSE)
