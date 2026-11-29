---
name: xiaoyou-agent-map
description: Use when the user asks to generate their AI Agent capability panorama / topology map ("画一张我的 Agent 全景图" / "Agent 能力图鉴"). Strictly fill my_agent.json and run scripts/build.py without modifying templates.
---

# XiaoYou Agent Map Skill

当用户要求为当前 Agent 生成「能力全景图 / Agent 图鉴」时，按以下固定流程执行：

1. 读取本仓库的 `PROMPT.md` 与 `tags/tag_library.json`。
2. 盘点当前 Agent 的真实 6 大区数据（用途、工具、模型、硬件、入口、记忆）：若支持多 profile / 多实例（如 Hermes 的 `~/.hermes/` 与 `~/.hermes/profiles/*`），须检索全部 profile 合并去重；**严格使用 `PROMPT.md` 锁定的二级白名单**，按模型区「接入方式 → 渠道 → 模型名」、「多模态/专项先分流」及硬件区「只写独立物理设备、不拆内部配件、不写软件服务」规则填写并脱敏；无需手填一级计数（脚本自动算）。
3. 从 `tags/tag_library.json` 原字选出最契合的 10 个标签写入 `top10_tags`（不要自行抽签）。
4. 在仓库根目录写出 `my_agent.json`（参考 `examples/sample_input.json`），**严禁修改 `template/` 和 `scripts/`**。
5. 运行 `python3 scripts/build.py my_agent.json`：
   - 若脚本报隐私拦截、二级白名单错误或错词校验失败，按提示修正 `my_agent.json` 后重跑。
   - 成功后**同时**将生成的 `output/<name>_map.png` 与可交互网页 `output/<name>_map.html` 一起交付给用户，并附上本次抽中的 5 个标签。（若本机未装浏览器导致未生成 `.png`，则交付 `output/<name>_map.html` 并提醒用户用浏览器打开后点击右下角「保存高清 PNG」。）
