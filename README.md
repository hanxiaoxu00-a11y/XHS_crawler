# XHS Crawler

Windows 11 上的 Python 笔记归档工具。当前提供单篇验证原型和共用基础设施。正式批量入口进度见 [TODO](docs/TODO.md)。

## 本地启动

使用 Python 3.10 以上版本和已安装的 Chrome。在项目根目录打开 PowerShell。已有项目虚拟环境时跳过第一行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m xhs_crawler --check
```

检查使用内存数据库，不登录、不抓取。单篇验证可运行 `.\.venv\Scripts\python.exe poc/browser_note.py`，按提示粘贴获准访问的链接。它使用独立浏览器目录，仅显示统计，遇到登录要求由本人操作。

数据、登录态、日志及报告统一放在 Git 忽略的 `data/`。不要分享登录目录、Cookie 或带令牌的链接。项目规则见 [AGENTS.md](AGENTS.md)。
