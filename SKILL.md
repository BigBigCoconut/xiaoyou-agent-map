---
name: xiaoyou-agent-map
description: Use when the user asks to generate their AI Agent capability panorama / topology map ("画一张我的 Agent 全景图" / "Agent 能力图鉴"). Strictly fill my_agent.json and run scripts/build.py without modifying templates.
---

# XiaoYou Agent Map Skill

当用户要求为当前 Agent 生成「能力全景图 / Agent 图鉴」时，按以下固定流程执行：

1. 读取本仓库的 `PROMPT.md` 与 `tags/tag_library.json`。
2. 盘点当前 Agent 的真实 6 大区数据（用途、工具、模型、硬件、入口、记忆），按 `PROMPT.md` 规则脱敏并评估权重。
3. 从 `tags/tag_library.json` 原字选出最契合的 10 个标签写入 `top10_tags`（不要自行抽签）。
4. 在仓库根目录写出 `my_agent.json`（参考 `examples/sample_input.json`），**严禁修改 `template/` 和 `scripts/`**。
5. 运行 `python3 scripts/build.py my_agent.json`：
   - 若脚本报隐私拦截或错词校验失败，按提示修正 `my_agent.json` 后重跑。
   - 成功后将生成的 `output/<name>_map.png`（若无本机浏览器则提供 `output/<name>_map.html`）交付给用户，并附上本次抽中的 5 个标签。
