# Claude Code 交接

只做交接验证时，PM 根据已授权的项目状态和近期工作日志，自行整理脱敏摘要。只写已验收结果、未解决项、下一项及授权边界。去掉路径、链接、凭据、原始内容和个人信息。取得本次外发授权后，在空目录调用已安装的 Claude Code。

```powershell
claude -p --safe-mode --tools "" --no-session-persistence --strict-mcp-config --system-prompt "仅复述当前阶段、下一项和权限边界，不执行操作。" "在此填写已获授权的脱敏摘要"
```

核对回答与本地状态是否一致。恢复工作前须重新核对 Git 和未提交变更。实际协作时，获授权后按根目录 AGENTS.md 接手。岗位沿用 agents/ 中的 PM、researcher、developer、tester、reviewer，测试、排障与审查分别沿用 skills/ 下的 run-tests、investigate-bug、code-review。安全模式禁用工具，此方式仅验证交接理解，不会自动安装或调用岗位和技能。
