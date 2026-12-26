# Codex 项目接入

从仓库根目录启动。根 AGENTS.md 指向 PM，四个 .codex/agents/xhs_*.toml 各引用 agents/ 对应岗位。示例请求「请调用 xhs_reviewer 只读审查本次差异」。同理可指定 xhs_researcher、xhs_developer、xhs_tester。仅按用户授权分派，无法识别时报告并按授权使用通用岗位。

使用 $run-tests、$investigate-bug 或 $code-review 指定工作流。通用源为 skills/<名称>/SKILL.md。为兼容 Windows 普通检出，.agents/skills/ 保存发布副本。仅编辑源文件，授权内同步并比对后一起提交。

```powershell
foreach ($name in 'run-tests','investigate-bug','code-review') {
    Copy-Item -LiteralPath "skills/$name/SKILL.md" -Destination ".agents/skills/$name/SKILL.md"
}
git diff --no-index -- skills .agents/skills
```

验收时在新项目会话查看可用角色与技能，逐项点名只读模拟，检查实际返回及权限边界。旧会话可能沿用启动时清单。项目未受信任时由用户自行决定信任设置。

参考 [Subagents](https://developers.openai.com/codex/subagents)、[Skills](https://developers.openai.com/codex/skills)、[项目指令](https://developers.openai.com/codex/guides/agents-md)。
