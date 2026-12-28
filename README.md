# XHS Crawler

把小红书笔记保存到电脑。正文存为 Markdown 文件，图片和视频可以分别选择下载。所有内容按作者和发布月份整理，重复运行时会跳过已保存且有效的内容。

| 想下载什么 | 把内容填在哪里 | 运行哪个文件 |
| --- | --- | --- |
| 指定的几篇笔记，可以来自不同作者 | 根目录的 `urls.txt` | [main_link.py](main_link.py) |
| 一个或多个作者主页上的可见笔记，可按日期筛选 | `config/accounts.json` | [main_account.py](main_account.py) |

## 安装

已在 Windows 11 上验证。先安装 Python 3.10 或更高版本和 Google Chrome。下载并解压本项目，在能看到两个 `main_*.py` 文件的目录打开 PowerShell，依次运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m xhs_crawler --check
```

看到 `OK` 表示依赖检查通过。下面两种方式任选一种。使用 IDE 时，选择 `.venv\Scripts\python.exe` 作为解释器，就能右键运行对应的 Python 文件。

## 方式一 · 按笔记链接下载

在项目根目录新建 `urls.txt`，每行粘贴一条完整的笔记网址，以 UTF-8 保存。也可以先运行一次 `main_link.py`，让程序创建空文件。

```text
https://www.xiaohongshu.com/explore/abc123
https://www.xiaohongshu.com/discovery/item/def456
```

把示例换成真实链接，保留原网址中问号后的参数。遇到短链接，先在 Chrome 打开，再复制地址栏里的完整网址。程序按笔记 ID 去重。

```powershell
.\.venv\Scripts\python.exe main_link.py
```

## 方式二 · 按作者主页下载

首次使用时，复制 [config/accounts.example.json](config/accounts.example.json)，将副本保存在同一目录并命名为 **`accounts.json`**。以后直接编辑 **`config/accounts.json`**。

每个作者填一项，用 `user_id` 或 `profile_url` 二选一。账号 ID 是主页网址中 `/user/profile/` 后、`?` 前的那串字符。例如 `https://www.xiaohongshu.com/user/profile/abc123?source=share` 的 ID 是 `abc123`。

```json
{
  "accounts": [
    {"user_id": "abc123"},
    {"profile_url": "https://www.xiaohongshu.com/user/profile/def456", "start": "2025-01-01", "end": "2025-12-31"}
  ]
}
```

把示例换成实际账号。上例会扫描第一位作者的全部可见笔记，第二位只下载 2025 年发布的笔记。日期按北京时间计算，包含起止日。只采集一位作者时，删掉多余的一行，最后一项末尾不要留逗号。

```powershell
.\.venv\Scripts\python.exe main_account.py
```

## 运行和登录

- 按提示分别选择是否下载图片和视频，输入 `Y` 下载，`N` 跳过。两个入口请分开运行。
- 默认在后台使用项目专用 Chrome，无需手动复制 Cookie。读取笔记时如弹出登录窗口，请在 5 分钟内扫码。
- 如果扫描主页时提示需要登录，可运行 `.\.venv\Scripts\python.exe poc/browser_note.py --headed`，按提示粘贴一条可访问的笔记链接，完成登录后再运行账号采集。遇到验证码或访问限制时请暂停。

以下选项加在运行命令末尾，两个入口都能用。

| 选项 | 用途 |
| --- | --- |
| `--check-input` | 只检查输入格式，不联网下载 |
| `--limit 3` | 先试 3 篇，按主页下载时每个账号最多处理 3 篇 |
| `--images y --videos n` | 保存正文和图片，跳过视频 |
| `--unattended` | 需要登录时暂停，不弹窗 |
| `--mode incremental` | 按主页检查更新，首次只看最新一批。按链接仍读取整个文件 |
| `--mode retry --body n --images y --videos n` | 根据已有记录只补图片，保留原来的输入文件 |

首次归档或中断后补缺，建议直接运行默认的全量模式。多账号、增量和补采仍在验证，详见[开发清单](docs/TODO.md)。

## 文件存在哪里？怎么知道有没有漏采？

- **正文和媒体**保存在 `data/小红书语料/作者/年-月/`，图片在 `image/`，视频在 `video/`。
- **采集结果**看终端最后的提示。打开 `data/reports/` 中对应的报告，在“失败与待处理清单”里查看笔记 ID、图片序号和失败原因。运行日志在 `data/logs/`。
- **采集记录**保存在 `data/database/xhs.db`，请和归档文件一起保留，方便下次去重和补采。

“已采齐”只覆盖本次有效链接或当时主页可见且符合日期条件的笔记。看到“未完成”时，即使失败数为零，也可能还有未扫描的页面。排除原因后，用原输入重新运行即可。

请只下载有权保存的内容，遵守平台规则并尊重作者权益。媒体画质取决于页面提供的资源，无法保证无水印或原始分辨率。请勿公开 `urls.txt`、`config/accounts.json` 或 `data/`，其中可能包含分享参数、登录信息和个人内容。

## 特别鸣谢

感谢以下项目的作者和贡献者分享实现思路。

- [dataabc/weibo-crawler](https://github.com/dataabc/weibo-crawler) 为多账号配置、历史作品归档和增量采集提供了参考。
- [JoeanAmier/XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader) 为批量处理笔记链接、解析图文和选择视频资源提供了参考。
