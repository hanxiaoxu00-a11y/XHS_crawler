# XHS Crawler

Windows 11 上的 Python 笔记归档工具。目前支持链接批量采集，账号入口及增量补采进度见 [TODO](docs/TODO.md)。

## 本地启动

使用 Python 3.10 以上版本和已安装的 Chrome。在项目根目录打开 PowerShell。已有项目虚拟环境时跳过第一行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m xhs_crawler --check
```

检查使用内存数据库，不登录、不抓取。单篇验证可运行 `.\.venv\Scripts\python.exe poc/browser_note.py`，按提示粘贴获准访问的链接。它使用独立浏览器目录，仅显示统计，遇到登录要求由本人操作。

数据、登录态、日志及报告统一放在 Git 忽略的 `data/`。不要分享登录目录、Cookie 或带令牌的链接。项目规则见 [AGENTS.md](AGENTS.md)。

## 链接采集

把有权访问的笔记链接写入根目录 `urls.txt`，UTF-8 编码，每行一条。支持 www.xiaohongshu.com 的 explore 和 discovery/item 链接，可混合作者。忽略空行与 # 开头的注释。首次运行缺少文件会创建空文件。

```powershell
.\.venv\Scripts\python.exe main_link.py --check-input
.\.venv\Scripts\python.exe main_link.py --limit 3 --images y --videos y
```

用 `--file "文件路径"` 指定其他 TXT。省略数量上限会处理全部去重后的有效链接。未指定媒体选项时会分别询问。

批量采集和单篇验证默认在后台运行 Chrome。检测到登录页或登录弹窗时，会临时显示项目专用 Chrome，请在 5 分钟内扫码。确认登录后会自动关闭窗口，回到后台重试当前笔记一次。超时、登录未生效或遇到安全验证时暂停。需要全程查看浏览器时加 `--headed`。不要同时运行两个使用同一浏览器目录的任务。

正文与媒体存入 `data/小红书语料/作者/年月`，查看 `data/reports` 获取本批结果。媒体只用页面实际提供的候选地址，无法保证无水印或原始分辨率。当前只在本批按 ID 去重，重复运行仍可能重新请求，既有同名文件不会被覆盖。

离线回归分别运行 `python -m unittest discover -s tests` 和 `python -m unittest discover -s poc`，请使用已安装依赖的虚拟环境。
