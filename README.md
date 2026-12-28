# XHS Crawler

Windows 11 上的 Python 笔记归档工具。按账号主页或链接采集，正文、图片、视频分别记录结果。验收进度见 [TODO](docs/TODO.md)。

## 账号 ID 填在哪里？

打开项目根目录下的 **`config/accounts.json`**，在 `accounts` 列表里填写每位作者的 `user_id`。如果文件不存在，先复制 [config/accounts.example.json](config/accounts.example.json)，将副本改名为 `accounts.json`。

从作者主页网址中复制 `/user/profile/` 后面、`?` 前面的那串字符。例如主页是 `https://www.xiaohongshu.com/user/profile/abc123?source=share`，就填 `abc123`。不要填昵称或复制问号后的分享参数。

```json
{
  "accounts": [
    {"user_id": "abc123"},
    {"user_id": "def456"}
  ]
}
```

把示例 ID 换成实际 ID。只采集一个账号就保留一行，最后一行末尾不加逗号。保存后右键运行 `main_account.py`，不用改 Python 代码或填写 `urls.txt`。

## 直接运行

在 IDE 里选择项目的 `.venv\Scripts\python.exe`，右键运行入口。

- `main_account.py` 读取本地 `config/accounts.json`，默认全量扫描，不需要填写 urls.txt。
- `main_link.py` 读取根目录 `urls.txt`，用于采集指定的笔记。

按提示决定是否下载图片和视频。默认后台运行，两个入口不要同时启动。

## 怎么知道有没有漏采

正常结束或捕获中断时，查看终端末尾和 `data/logs/` 的当日日志，再打开提示的 `data/reports/` 报告。

| 提醒 | 含义 |
|---|---|
| 本次可见范围已采齐 | 全量扫描确认到达末页，选中范围内每篇都有处理结果，未发现未完成的任务。只覆盖当时可见且符合日期条件的作品。 |
| 有漏采 | 查看报告的“失败与待处理清单”，按笔记 ID、链接、正文、图片序号或视频及原因定位。 |
| 未完成 | 运行中断、输入有误或主页未扫完。未发现的笔记无法列出 ID，失败数为零也不能认定采全。 |
| 本次范围处理结束 | 增量、补采、限量或媒体未全选时，仅说明本次范围的处理结果。 |

已有有效正文计入跳过，不算漏采。成功数按本轮写入统计，图片按张计算。报告依赖任务记录和运行时文件检查，不替代逐个媒体解码。若强制结束进程、断电或磁盘写满，可能没有结尾报告，此时先检查日志，再全量重跑补缺。

## 本地启动

使用 Python 3.10 以上版本和已安装的 Chrome。在项目根目录打开 PowerShell。已有项目虚拟环境时跳过第一行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m xhs_crawler --check
```

检查使用内存数据库，不登录、不抓取。单篇验证可运行 `.\.venv\Scripts\python.exe poc/browser_note.py`，按提示粘贴获准访问的链接。它使用独立浏览器目录，仅显示统计，遇到登录要求由本人操作。

数据、登录态、日志及报告统一放在 Git 忽略的 `data/`。不要分享登录目录、Cookie 或带令牌的链接。项目规则见 [AGENTS.md](AGENTS.md)。

## 账号采集

在 `config/accounts.json` 中也可以用 `profile_url` 填写主页地址。每个账号可单独设置 `start` 和 `end`，日期按北京时间，起止日均包含，不填则不限制。本地账号配置不进入 Git。

```powershell
.\.venv\Scripts\python.exe main_account.py --check-input
.\.venv\Scripts\python.exe main_account.py --mode full --images y --videos y
.\.venv\Scripts\python.exe main_account.py --mode incremental --images y --videos y
.\.venv\Scripts\python.exe main_account.py --mode retry --body n --images y --videos n
```

可用 `--account` 临时指定账号 ID 或主页，用 `--start 2025-01-01 --end 2025-12-31` 限定日期。`--concurrency` 控制同时加载的主页数（1–3）。多账号实际联调仍待验收。

两个入口都支持 `full`、`incremental` 和 `retry`。全量重跑会重新发现列表，按已有文件和数据库状态跳过已完成内容。账号增量首次只看最新一批，后续按已知作品停止；链接增量仍检查输入文件。补采时仍需提供相应账号或链接。上例仅补图片，包含之前主动跳过的图片。增量和补采建议先小范围核对。

## 链接采集

把有权访问的笔记链接写入根目录 `urls.txt`，UTF-8 编码，每行一条。支持 www.xiaohongshu.com 的 explore 和 discovery/item 链接，可混合作者。忽略空行与 # 开头的注释。首次运行缺少文件会创建空文件。

```powershell
.\.venv\Scripts\python.exe main_link.py --check-input
.\.venv\Scripts\python.exe main_link.py --limit 3 --images y --videos y
```

用 `--file "文件路径"` 指定其他 TXT。省略数量上限会处理全部去重后的有效链接。未指定媒体选项时会分别询问。

读取笔记时检测到登录页或登录弹窗，会临时显示项目专用 Chrome，请在 5 分钟内扫码。确认登录后自动返回后台重试当前笔记一次。主页扫描遇到登录要求、验证码或访问限制会暂停。需要查看浏览器时加 `--headed`，批量入口不希望弹窗时加 `--unattended`。

正文与媒体存入 `data/小红书语料/作者/年月`。两个入口共享 `data/database/xhs.db`，按笔记 ID 核对已保存任务。媒体只用页面实际提供的候选地址，无法保证无水印或原始分辨率。请保留数据库和归档目录。

离线回归分别运行 `python -m unittest discover -s tests` 和 `python -m unittest discover -s poc`，请使用已安装依赖的虚拟环境。
