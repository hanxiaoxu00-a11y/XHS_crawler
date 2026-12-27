# 项目状态

2026-12-27 · 新 CLI 会话运行验收通过，旧会话仍不可用。当时停在 0A。无业务代码和已知业务 Bug。

## 已完成与决策

原文基线 abfdce8，通用团队 00ceeec。a0d2386 新增 .codex/agents、.agents/skills、adapters/codex，更新 TODO、本文件和根工作日志。主对话兼 PM，四个专业岗位引用通用定义。Windows 采用可移植副本，变更时按适配说明同步。PRD 保持原样。

## 首轮验收记录

| TODO | 场景与预期 | 实际与证据 |
|---|---|---|
| 0.1–0.4 | 五岗位、三流程、项目规则可读 | 通过。quick_validate 三项成功，通用与发布目录无差异 |
| 0.5–0.6 | 恢复阶段与限制 | 同模型只读子任务从状态及日志正确指出 0A 和禁止进入 Phase 1。跨模型未测 |
| 0.7 | 新 Codex 识别项目配置 | 通过。CLI 0.180.0-alpha.5.1 的 debug prompt-input 命中根规则及四个角色的名称和描述。app-server skills/list 返回三个项目路径且启用 |
| 0.8 | PM 分派、只读边界 | 主对话实际调度 tester、reviewer 和两个 default 分别按四份岗位执行，最多三个并行，未写文件 |
| 0.8 | 三流程模拟 | 子任务显式读取发布版 Skill。无代码时报告未执行，补图覆盖场景仅提出逐图判重假设，审查识别模拟 Cookie 日志泄露。未实测用户快捷调用 |
| 0.7–0.8 | 原生角色点名 | 配置前启动的当前会话调用 xhs_researcher 返回 unknown agent_type。其余原生调用、新会话用户直调未验证 |

## 0A 补验 · 2026-12-27

基线 a0d2386。原桌面对话逐个点名四个角色均报 unknown agent_type。在同一项目用 codex exec --ephemeral --sandbox read-only --json 启动新会话，按用户请求以角色名指定原生类型。首次上下文加载失败后，新会话报告采用独立上下文重试成功。捕获四组 spawn_agent 和 wait 完成事件，最终 turn.completed，退出码 0。以下为临时子线程 ID 前缀。

| 原生类型 | 线程前缀 | 显式技能与实测返回 |
|---|---|---|
| xhs_researcher | 01a2b3e3-dd02 | 正确说明技术调研、来源核验、可行性及风险评估职责 |
| xhs_developer | 01a2b3e4-0382 | $investigate-bug 对比两次环境，保留旧会话未刷新配置假设，根因未证实 |
| xhs_tester | 01a2b3e4-2921 | $run-tests 报告无业务代码，零用例未执行，符合预期 |
| xhs_reviewer | 01a2b3e4-4c71 | $code-review 对模拟 Cookie 明文日志提出阻止合入及脱敏验证建议 |

技能源与发布副本比对一致，子任务结束后工作区仍干净。0.7、0.8 点名验收覆盖新 CLI 自然语言指定角色和技能，由 Codex 执行调度。未验证桌面新窗口的交互入口。旧对话遇到相同错误时使用加载项目配置的新会话。未测试真实采集。

## 当前阶段

Phase 1 公开研究完成，1.1 全部、1.2 限制记录、1.3 初步报告已交付。下一步待授权后验证 1.2 的 15 项。未进入 Phase 2。 详见 [调研报告](research/TECH_RESEARCH.md)。未登录或运行采集。

### 单篇笔记原型

Phase 1 原型验证中。Python 3.13.5，运行 python -B -m unittest discover -s poc -v，6 项模拟测试通过。使用 python poc/note.py --url "标准链接" 或 --json 指定笔记对象文件。输出仅供本地检查，媒体地址可能含临时参数。假设公开页面含 window.__INITIAL_STATE__ 和 noteDetailMap，未实测。下一步验证真实样本，仍有 15 项待验。

单条分享链接匿名实测返回 HTTP 302 至 /login，已停止，15 项仍待验证。

Phase 1 使用 .venv 和 poc/requirements.txt。curl_cffi 匿名首条仍跳转登录页，未继续。可选 --cookie-file 仅用模拟值测试。未读取真实 Cookie，15 项真实验证仍待完成。

### Chrome 真实样本验证

Phase 1 使用 .venv 下 python poc/browser_note.py，粘贴单条分享链接。独立 Chrome 配置位于 data/browser_profile，已确认 Git 忽略。复用该目录，无需导出 Cookie。当前为验证程序，仅输出统计。

22 条均匹配笔记 ID，18 条图文、4 条视频。标题、作者 ID、昵称、发布时间均解析成功。21 条非空正文，第 6 条两次为空，尚未核对原文。媒体仅提取候选地址，未验证下载或原图。第 2 条出现登录提示后恢复读取，未独立确认登录身份。未进入 Phase 2。

Phase 1 两篇实测。2 份 Markdown、4 张 WebP 和 1 个 MP4 已存于本地 data/小红书语料。图片解码、视频播放至末尾均通过。原图、无水印及最高画质未确认。下载为一次性验证，尚未集成到正式入口。

TODO v2.2 按交付结果合并任务。当前仍在 Phase 1，历史进度以实测记录为准，新旧勾选数量不直接比较。

Phase 0B · Claude Code 脱敏交接通过。当前任务已授权 Phase 1 至 3，止于基础设施。

Phase 1 已核对空正文、媒体质量、登录复用和单页置顶。无水印原图无法保证。跨页待第二个公开主页。

Phase 2 已完成。Windows 下可运行 python -m xhs_crawler --check，无需访问采集数据。

Phase 3 共用基础设施通过隔离测试。用户已追加 Phase 4，实测限 3 篇。

Phase 1 的公开主页跨页对照已完成，1 至 3 均验收。用户同意 Phase 4 实测 3 篇。

Phase 0–4 已按本次范围验收，停止于 Phase 4。共 62 行、61 个唯一链接。正式入口实测前 3 篇，3 份正文、14 张图片、2 个视频。混合作者仅离线测试，原图及无水印不保证。其余链接未采集。Phase 5 未启动。

Phase 4 后台模式已启用。批量和单篇均默认无头运行，--headed 可全程显示。登录有效时实测视频和图文各 1 篇成功。登录失效后切换窗口为模拟验证。
