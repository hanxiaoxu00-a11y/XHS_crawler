# AI 工作日志
## 2026-12-27T03:38:51 · chore: initialize repository and preserve original documents

为保存原始基线，初始化本地 Git，纳入 docs 下四份原文、新建 .gitignore 和本日志。已核对目录和 Git 身份可用性，无业务代码可测。提交以同名标题定位，下一条补记短 ID。

## 2026-12-27T03:39:37 · feat: establish portable AI agent team and workflows

前次 abfdce8。为统一接手流程，规范 docs/BOOTSTRAP.md、AI_TEAM、TODO，新增 PROJECT_STATUS、AGENTS.md、agents/ 和 skills/。三个 quick_validate 通过，五个忽略样例命中，PRD 未改。待验证运行时识别。

## 2026-12-27T03:40:51 · chore: configure and validate Codex integration

前次 00ceeec。为接入 Codex，新增 .codex/agents、.agents/skills 和 adapters/codex，更新 docs/TODO.md 与 docs/PROJECT_STATUS.md。四个 TOML 解析成功，角色列表探测接口不可用，改用新 CLI 提示输入核对名称与描述，四项命中。三个项目技能已启用，四次只读岗位任务及三项模拟见状态表。当前会话原生角色调用失败，用户直调待验。无业务测试。提交 ID 按本条同名标题用 git log 查询。

## 2026-12-27T03:47:28 · docs: record Phase 0A native agent and skill acceptance

前次 a0d2386。补验原生调用，更新 docs/PROJECT_STATUS.md、docs/TODO.md 和本日志。旧会话四项均报未知类型。新临时只读 CLI 采用独立上下文重试后四个原生岗位和三个显式技能均返回预期结果，详见状态表。技能目录比对无差异。业务用例未执行，旧会话原因未定，未进入 Phase 1。提交 ID 按本条同名标题查询。

## 2026-12-27T17:58:23 · docs: review Weibo Crawler configuration and incremental collection

前次 970534d。核对公开资料，更新 TECH_RESEARCH、TODO、PROJECT_STATUS 和本日志。仅文档与源码核查，未运行第三方代码。

- 阅读 Weibo Crawler README：已核对配置与媒体章节
- 研究账号配置方式：ID 列表或文件
- 研究历史作品获取方式：按日期和起始页扫描
- 研究全量与增量采集：滚动窗口或按账号保存日期
- 研究图片和视频下载：图片视频分开选择

## 2026-12-27T17:59:10 · docs: assess XHS parsing media and reuse limits

前次 f559d29。核对公开资料，更新 TECH_RESEARCH、TODO、PROJECT_STATUS 和本日志。仅文档与源码核查，未运行第三方代码。

- 阅读 XHS-Downloader README：核对功能与限制
- 研究笔记解析实现：标题与描述分开提取
- 研究图片原始地址解析：按图片列表读取候选地址
- 研究无水印图片下载：无水印和原始分辨率待验
- 研究视频地址解析：存在多种选流策略
- 检查参考项目许可证：微博未见明确许可，小红书项目 GPLv3
- 确认第三方代码复用和分发限制：核对分发条件，附加声明待澄清，不复制代码

## 2026-12-27T17:59:23 · docs: record access limits and preliminary MVP findings

前次 053788b。核对公开资料，更新 TECH_RESEARCH、TODO、PROJECT_STATUS 和本日志。仅文档与源码核查，未运行第三方代码。

- 记录接口限制和登录限制：已记录 Cookie 与历史扫描限制
- 整理可实现功能：链接解析有源码参考
- 整理存在限制的功能：原图和视频质量需实测
- 整理暂不可实现的功能：暂无证据判定绝对不可行，无法承诺完整历史
- 整理技术风险：分页、截断、画质、复用风险已列出
- 给出 MVP 技术方案：建议先验证单篇再扩展账号

## 2026-12-27T18:04:00 · feat: prototype single note parsing

前次 ba4b153。为核对单篇解析可行性，按公开字段独立实现，更新 TODO 与状态。
- poc/note.py 支持标准链接、JSON、原文与媒体候选地址。使用北京时间显示，禁止自动跳转。
- poc/test_note.py 模拟链接与 ID 校验、域名拒绝、图片缺位、视频封面与备用地址、正文缺失、403 停止。6 项通过，无真实请求。未验证网页结构和媒体可用性。

## 2026-12-27T18:10:12 · test: record anonymous login redirect

前次 4366c9f。匿名请求返回 302，复核目标为同站 /login，未跟随、未登录、未获取笔记。仅更新 TODO、项目状态和本日志，未保存分享参数。

## 2026-12-27T18:19:27 · feat: support shared note links and optional local cookies

前次 4ef01a2。同步 TODO、状态与日志。
- pip 直连失败后从官方 PyPI 取包并核对 SHA256。Python 3.10 项目虚拟环境安装 curl_cffi 0.17.1，选用兼容的 pycparser 2.23，pip check 通过。新增 poc/requirements.txt。
- 修改 poc/note.py，支持分享文本、可选本地 Cookie 文件、第二种页面结构、图片候选及视频排序。修改 poc/test_note.py，7 项离线测试通过。
- 实测第一条匿名请求返回 HTTP 302 至 /login，停止其余 21 条。未取得正文或媒体，不记录链接和凭据。

## 2026-12-27T18:27:02 · feat: verify shared notes through isolated Chrome

前次 d06468d。更新 TODO 和项目状态，不记录链接、账号或 Cookie。
- 项目 .venv 安装 Playwright 1.66.1、greenlet 3.2.4，PyPI 校验及 pip check 通过，更新 poc/requirements.txt。
- 新增 poc/browser_note.py，复用本机 Chrome。改进 poc/note.py 的共享链接解析与平台 CDN 候选处理。poc/test_note.py 等 8 项离线回归通过。
- 逐条实测 22 个 ID。标题、作者 ID 和昵称、发布时间 22 条，正文 21 条非空，第 6 条为空待核。解析 18 条图文和 4 条视频。首条播放器元数据高度 720。仅验证媒体候选，未保存文件，未验证最高画质。
- 独立窗口提示登录后恢复，未读取账号或导出凭据。未验证账号身份、Cookie 登录与历史分页。

## 2026-12-27T18:30:39 · fix: preserve normalized video URLs and verify two media samples

前次 566eec7。更新 TODO 和项目状态。
- 两篇正文已保存并回读。图文 4 张 WebP 均返回 HTTP 200，Chrome 本地解码通过。
- poc/note.py 修正视频地址校验后仍返回原始 HTTP 链接的问题，poc/test_note.py 新增回归，9 项通过。
- MP4 返回 HTTP 200，974429 字节，1280×720，约 5.65 秒，本地静音播放至结束，另验跳转中段和尾段。临时下载流程未纳入产品入口。样本、分享参数、登录数据均不提交。

## 2026-12-27T18:31:35 · docs: simplify project milestones and acceptance tasks

前次 88d568f。按用户要求精简 docs/TODO.md，从 394 项合并为 34 项，删除大小号等指定测试样本，保留多账号验收。将空正文核对和视频画质列为待验，同步 docs/PROJECT_STATUS.md。已核对 11 个阶段、文档链接及勾选状态。PRD 和代码未改，未运行采集。

## 2026-12-27T18:34:57 · docs: verify Claude Code handover with sanitized summary

前次 497dc71。同步 TODO 和项目状态。新增 adapters/claude/README.md。Claude Code 2.1.352 安全模式单轮、工具禁用，claude-sonnet-5-5 正确复述 0A、0B 进度、空正文待核及 Phase 4 未授权。仅测脱敏摘要恢复。

## 2026-12-27T18:38:00 · docs: record browser session and sample quality checks

前次 11471de。同步 TODO 和项目状态。更新 docs/research/TECH_RESEARCH.md。实测第 6 条页面及字段同为空，视频最高 720p，第 3 条有压缩图。登录上下文与同站内存 Cookie 复测身份一致。24 条主页含置顶，待跨页。

## 2026-12-27T18:39:00 · chore: initialize shared Python package and check Windows startup

前次 7ae7d73。同步 TODO 和项目状态。新增 xhs_crawler 包、共用路径配置、离线检查、README 与根依赖清单，原型引用同一份依赖。隔离环境从本地已校验的 wheel 安装，Python 3.10 指定 pycparser 2.23，pip check 和启动通过。补充 .gitignore，13 个常见敏感路径样例命中，未发现已跟踪的忽略文件。

## 2026-12-28T03:09:30 · feat: persist task history and validate archive files and reports

前次 8f56d75。同步 TODO 和项目状态。xhs_crawler/database.py 实现 SQLite 事务、去重、来源、进度和分任务历史。files.py 实现原子发布、格式与摘要检查、文件状态核对。reporting.py 增加日志脱敏和分批报告。tests/test_infrastructure.py 的 9 项隔离测试通过，涵盖重开、回滚、防覆盖、故障和计数。

## 2026-12-28T03:10:35 · docs: verify pagination and pinned notes against shared IDs

前次 5577ef1。同步 TODO 和项目状态。docs/research/TECH_RESEARCH.md 增补跨页和置顶核验。主页 367 条去重至 365，覆盖 61 个已知 ID，含 2 条置顶，已到可见末页。

## 2026-12-28T03:13:06 · feat: collect a bounded batch of shared links and report verified downloads

前次 660d6fd。同步 TODO 和项目状态。新增 main_link.py、xhs_crawler/browser.py、links.py 和 tests/test_links.py；复用 poc 单篇逻辑，补充数据库失败留存、报告及 README。
- 输入检查发现第 41 行重复，未发现无效行。按授权仅采集前 3 个唯一 ID，原始链接和数据不进入 Git。
- 正文回读、媒体摘要核验、14 张图片解码、1080p 和 720p 两个视频本地播放及中段和 96% 位置跳转通过。未逐帧或全程检查。
- 批次 report_20261228_031224_9190d151323b.md 和 SQLite 统计一致，0 项待补采。13 项正式模块测试和 9 项原型回归通过，含模拟多作者、媒体失败、异常暂停。

## 2026-12-28T03:15:12 · feat: run Chrome in the background and show login only when needed

前次 f1cf10e。同步 TODO 和项目状态。更新 main_link.py、poc/browser_note.py、xhs_crawler/browser.py 和 links.py，共用专用 Chrome 会话，登录时显示窗口，成功后返回后台重试当前笔记一次。README 补充用法。tests/test_browser_session.py 和 test_links.py 覆盖切换、关闭、超时及限制处理。20 项模块、9 项原型回归通过。后台实测 2 篇正文和媒体地址，未重新下载或注销账号；真实扫码切换待自然失效时验证。

## 2026-12-28T08:35:12 · feat: complete account collection handoff and report missing notes at run end

前次 a2c27dd。同步 TODO 和项目状态。补记上次中断的开发。创建空 urls.txt（本地忽略），新增 main_account.py、accounts、archive、runner，调整 main_link、browser、database、files、links、reporting 和 .gitignore。增加主页分页与日期筛选、已完成任务复用、重试与互斥等。原库备份在本地。首次全量中断，后续本地全量运行成功，重扫列表并跳过已完成任务，并非直接跳转到断点页。
- 本次只读检查 report_20261228_035808_37a3dc378924.md、日志、SQLite 与归档文件。365 篇，可见末页 12 批，365 份正文、2136 张图、116 个视频，均与登记摘要一致。核对范围限于已发现作品和已登记文件，不代表逐一比对平台原件。
- 新增批次范围和漏采提醒，更新 README、config/accounts.example.json、tests/test_links.py、tests/test_completion.py。正式模块 23 项、原型 9 项测试通过。使用只读数据库重算结论，未改历史报告、未访问平台。

## 2026-12-28T09:43:12 · docs: explain where to list profile IDs

前次 be9323a。同步 TODO 和项目状态。README 增补主页 ID 提取方法、单账号及多账号写法。示例通过 JSON 和 Account.parse 检查，未读取或修改个人账号内容。

## 2026-12-28T10:10:41 · docs: reconcile implementation and acceptance progress

前次 707e21b。根据已有代码、测试清单和历史验收记录，更新 docs/TODO.md 和 docs/PROJECT_STATUS.md。核对 11 个阶段，已勾选 33 项，待办 8 项。仅修正文档，未重新执行测试或采集。

## 2026-12-28T13:35:52 · docs: publish download guide and fix account example

前次 5750da3，已核对 GitHub master 与本地基线一致。为方便首次使用，重写 README.md，列出按链接和按主页下载的操作、登录及漏采检查，鸣谢 dataabc/weibo-crawler 和 JoeanAmier/XHS-Downloader。修复 config/accounts.example.json 中不符合 JSON 格式的注释，改用虚构示例。同步 docs/TODO.md 和 docs/PROJECT_STATUS.md。

离线环境检查通过。两个入口分别识别 2 个示例账号、2 条示例链接，README 的 JSON、相对链接和命令行选项已核对。未读取个人账号配置，未重新采集或执行完整回归。已检查常见敏感字段和本地数据路径，未改写历史，旧提交仍含分享参数。许可证待讨论。
