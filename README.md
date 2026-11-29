# xiaoyou-agent-map · 我的 Agent 长什么样？

一句话让你的 AI Agent 自动盘点自己的真实能力、工具、模型、记忆与使用习惯，生成一张**高质感、零重叠、可直接晒图对比**的个人 Agent 能力全景图鉴。

支持所有能读文件、跑命令的 AI Agent：**Hermes Agent、Claude Code、OpenClaw、Cursor、Codex、OpenCode** 等通用。

![小柚能力全景图示例](examples/xiaoyou_preview.png)

## 怎么用（极简一步）

直接把下面这句话发给你的 Agent 就行：

> 请克隆 `https://github.com/BigBigCoconut/xiaoyou-agent-map`，严格按照里面的 `PROMPT.md` 盘点我的真实数据，填好 `my_agent.json` 后运行 `python3 scripts/build.py my_agent.json`，把生成的全景图和可交互网页一起发给我。

## 为什么这套模板不会画歪？

- **纯填空，不让模型自己画图**：画布配色、防重叠物理布局、字号层级、动态画幅、少配自动均分圆盘全部锁死在 `template/topology.html` 和 `scripts/build.py` 里，再弱的模型也能出同款质感。
- **内置 201 词趣味标签库 + 真随机抽签**：你的 Agent 按契合度排出 Top 10，脚本自动保底第 1 名、从第 2~10 名真随机抽 4 个上墙，每次都有梗。
- **自动隐私防泄密**：脚本内置脱敏检测，自动拦截邮箱、IP、API Key/Token、手机号和本地绝对路径，防止晒图翻车。
- **零外部依赖**：纯 Python 3 标准库运行，无需 `pip install`。自动调用本机 Chrome / Edge / Chromium 静默导出 3200×2560 高清 PNG；如果没有装浏览器，也会输出单文件 HTML，双击打开点右下角「保存高清 PNG」即可。

## 无桌面服务器 / 浏览器路径说明

`scripts/build.py` 导出 PNG 时会按以下顺序自动探测浏览器：

1. 命令行参数 `--browser`（或 `--chrome`）
2. 环境变量 `CHROME_PATH` / `CHROMIUM_PATH` / `BROWSER_PATH` / `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` / `PUPPETEER_EXECUTABLE_PATH`
3. `PATH` 与系统常见路径（Chrome / Chromium / Edge / Brave）
4. Playwright / Puppeteer 缓存目录（`~/.cache/ms-playwright`、`~/.cache/puppeteer`）

无桌面环境或自定义安装路径下，**无需手动建软链**，直接指定路径即可：

```bash
python3 scripts/build.py my_agent.json --browser /path/to/chrome
# 或
CHROME_PATH=/path/to/chrome python3 scripts/build.py my_agent.json
```

如果机器完全没有装浏览器，脚本仍会正常生成 `output/<name>_map.html`，拖到本地浏览器打开点右下角「保存高清 PNG」即可。

## 仓库结构

- `PROMPT.md` / `SKILL.md`：给任意 Agent 读的执行说明书（含非量化内容的盘点与脱敏规则）
- `tags/tag_library.json`：201 词 / 15 大类完整标签库
- `template/topology.html`：锁定好的渲染与防重叠引擎
- `scripts/build.py`：一站式校验、脱敏、抽签与出图脚本
- `examples/sample_input.json`：纯文字填空表示例

## License

MIT
