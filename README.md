# PDF Engine — AGPL-3.0

這是可獨立部署的 PDF 解析服務，程式碼以 **AGPL-3.0** 提供。服務使用 PyMuPDF 與 PyMuPDF4LLM 1.27.2.3；兩項上游元件另有 Artifex 商業授權選項。請閱讀 [`pdf_engine/COPYING.AGPLv3`](pdf_engine/COPYING.AGPLv3) 與 [`pdf_engine/NOTICE`](pdf_engine/NOTICE)。**PyMuPDF Layout 不安裝、不啟用。**主系統僅透過 HTTP 呼叫此服務，不在主系統 Python 環境 import PyMuPDF。獨立部署是否影響組合著作或交付義務仍待法務判定；本文件不是法律意見。

## 版本與內容

- 服務版本：`0.1.0`；HTTP 契約：`/v1`。
- PyMuPDF／PyMuPDF4LLM：`1.27.2.3`；`tabulate`：`0.10.0`。精確 hash 見 `pdf_engine/requirements.lock`。
- 原始碼對應：[`VERSION-MAP.md`](VERSION-MAP.md)。API：[`API.md`](API.md)。
- 套件只含服務、授權文件、建置資料和合成 PDF 測試；沒有應用程式、資料庫或實際文件。

## 建置

先取得上游套件**對應版本**的原始碼封存檔並核對 SHA-256：

```sh
python3 pdf_engine/source_bundle.py --fetch
python3 pdf_engine/source_bundle.py
```

封存檔放在 `pdf_engine/source-bundle/`，不納入 Git；建置時會複製進映像並再次驗證。映像安裝以 hash lock 限定的三套 wheel 為準，不會依 PyMuPDF4LLM 的預設相依規則裝回 Layout。

```sh
docker build --pull=false -t pdf-engine:0.1.0 -f pdf_engine/Dockerfile .
```

建置完成後可檢查容器內的 wheel：

```sh
docker run --rm --network none --entrypoint python pdf-engine:0.1.0 /app/preflight.py
```

## 執行

將服務放在僅供授權客戶端連線的私有容器網路，不公開主機埠。下列指令是獨立示例，執行前先建立並限制該網路：

```sh
docker network create --internal pdf-engine-private
docker run --rm --name pdf-engine --network pdf-engine-private pdf-engine:0.1.0
```

服務預設監聽容器的 `8090` 埠，`GET /health` 用於健康檢查。可用 `PDF_ENGINE_PORT` 更改埠，並可設定 `PDF_ENGINE_TOKEN` 讓客戶端以 `X-Pdf-Token` 標頭驗證。服務不接主機檔案路徑，請以 HTTP body 傳送 PDF bytes；不要把文件內容或憑證寫入日誌。

## 測試

在隔離虛擬環境安裝與映像相同的 hash lock，再安裝測試工具。使用 `uv pip sync` 是為了不讓 PyMuPDF4LLM 宣告的 Layout 相依被一般 `pip install` 補回。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install uv==0.13.0
.venv/bin/uv pip sync --python .venv/bin/python --require-hashes pdf_engine/requirements.lock
.venv/bin/python -m pip install pytest==9.1.1
PYTHONPATH=. .venv/bin/python -m pytest -q pdf_engine/tests
```

測試 PDF 均由程式當場產生，不含真實文件。

## English summary

PDF Engine is a standalone AGPL-3.0 PDF parsing service using PyMuPDF and PyMuPDF4LLM 1.27.2.3. PyMuPDF Layout is excluded. The main application calls this service over HTTP and does not import these libraries. Fetch and verify the pinned upstream source archives before building. Keep the service on a private network. The legal implications of the service boundary and distribution remain subject to legal review.
