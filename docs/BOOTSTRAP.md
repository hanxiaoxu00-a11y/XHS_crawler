# BOOTSTRAP.md
# XHS Crawler 项目启动与 Agent 团队初始化说明

## 一、文件用途

本文件是 XHS Crawler 项目的首次 AI 接入入口。

无论使用 Codex、Claude、DeepSeek 或其他 AI 编程工具，首次接手项目时，都应优先阅读本文件。

本文件用于指导 AI：

1. 了解项目结构。
2. 读取项目核心文档。
3. 初始化通用 Agent 团队。
4. 创建对应 AI 工具的适配配置。
5. 验证 Agent 和 Skills 是否正常工作。
6. 建立 Git 版本管理和工作日志机制。

本文件不替代 PRD、TODO、AI_TEAM 和 AGENTS.md。

## 二、项目基本信息

项目名称：XHS Crawler

项目根目录：
D:\code\mycode\github\xhs-crawler\

数据目录：
D:\code\mycode\github\xhs-crawler\data\

项目开发语言：Python

项目架构：传统、简单、易维护的 Python 分层架构。

## 三、首次接手必须读取的文件

本清单仅在授权内使用。已初始化后按 PROJECT_STATUS.md 恢复，不重复初始化。按以下顺序读取：

1. docs/BOOTSTRAP.md
2. docs/PRD.md
3. docs/TODO.md
4. docs/AI_TEAM.md
5. AGENTS.md
6. docs/PROJECT_STATUS.md（如果已经存在）
7. ai_work_log.md（如果已经存在）

如果某个文件不存在：

- 不得假装已经读取。
- 检查是否需要创建。
- 不得擅自编造缺失的需求。
- 向用户报告缺失情况。

## 四、初始化前检查

1. 检查项目目录。
2. 检查现有代码和配置。
3. 检查 Git 仓库状态。
4. 检查已有 Agent 配置。
5. 检查已有 Skills。
6. 检查 ai_work_log.md。
7. 不得覆盖已有有效配置。
8. 不得删除已有 Git 历史。

## 五、Agent 团队初始化

按照 docs/AI_TEAM.md 创建通用 Agent 定义：

agents/
- PM.md
- researcher.md
- developer.md
- tester.md
- reviewer.md

创建通用工作流程：

skills/
- run-tests/SKILL.md
- investigate-bug/SKILL.md
- code-review/SKILL.md

创建项目级规则：

- AGENTS.md

创建项目状态文件：

- docs/PROJECT_STATUS.md

以上文件如果已经存在，应先检查并在现有基础上更新，不得直接覆盖。

## 六、AI 工具适配

当前首先配置 Codex。

根据 Codex 当前支持的配置规范：

1. 创建 Codex Subagents 配置。
2. 创建 Codex Skills 配置。
3. 建立通用 Markdown 与 Codex 配置之间的映射。
4. 验证 Agent 是否可以被识别。
5. 验证 Skills 是否可以被调用。
6. 验证 PM 是否能够调度专业 Agent。

暂时不强制创建 Claude 和其他模型的完整适配配置。

后续需要切换模型时，再根据实际工具能力增加适配。

不得假设不同 AI 工具能够直接读取相同的专用配置格式。

## 七、权限与协作要求

1. PM 负责统一调度。
2. 用户可以直接调用任意专业 Agent。
3. Researcher 默认只做调研。
4. Developer 负责代码修改。
5. Tester 默认不修改生产代码。
6. Reviewer 默认只做代码审查。
7. 重要架构调整需要用户确认。
8. 不得擅自删除用户数据。
9. 不得擅自 Git Push。
10. 避免多个 Agent 同时修改同一文件。

岗位规则不能代替实际工具的沙箱和审批权限。

## 八、Git 与 AI 工作日志

1. 检查或初始化 Git。
2. 检查 .gitignore。
3. 确保 ai_work_log.md 纳入版本管理。
4. 确保 Agent 通用定义纳入版本管理。
5. 确保 Skills 纳入版本管理。
6. 确保 Cookie 和采集数据不进入 Git。
7. 每次实际项目修改后更新 ai_work_log.md。
8. 每次工作日志更新对应 Git Commit。
9. 提交失败时必须如实报告。

## 九、初始化验收

完成后必须验证：

- [ ] 五个 Agent 通用定义存在。
- [ ] 三个 Skills 存在。
- [ ] AGENTS.md 配置完成。
- [ ] Codex Subagents 可以识别。
- [ ] Codex Skills 可以调用。
- [ ] PM 可以调度专业 Agent。
- [ ] 用户可以直接调用专业 Agent。
- [ ] Git 正常工作。
- [ ] ai_work_log.md 正常工作。
- [ ] PROJECT_STATUS.md 已建立。

不得仅凭配置文件存在就宣称 Agent 已经可以正常工作。

必须实际验证。

## 十、初始化完成后的行为

初始化完成后：

1. 更新 ai_work_log.md。
2. 更新 docs/PROJECT_STATUS.md。
3. 更新 docs/TODO.md 中 Phase 0A 的实际完成情况。
4. 创建 Git Commit。
5. 向用户报告实际完成情况。
6. 等待用户确认是否进入 Phase 1。

特别注意：

本次任务仅为 Agent 团队初始化。

不得擅自开始 XHS Crawler 爬虫功能开发。