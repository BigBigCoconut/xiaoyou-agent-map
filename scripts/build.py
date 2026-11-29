#!/usr/bin/env python3
"""
xiaoyou-agent-map 一站式构建脚本（纯 Python 3 标准库，零外部依赖）

用法：
  python3 scripts/build.py my_agent.json
  python3 scripts/build.py examples/sample_input.json --out output/xiaoyou
  python3 scripts/build.py my_agent.json --seed 42
  python3 scripts/build.py my_agent.json --browser /path/to/chrome
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
TAG_LIB_PATH = ROOT_DIR / "tags" / "tag_library.json"
TEMPLATE_PATH = ROOT_DIR / "template" / "topology.html"

# 固定六大区视觉定义（锁定配色、名称、黄金角度、自动计数单位与二级白名单）
SECTOR_SPECS = [
    {
        "id": "usage",
        "label": "用途",
        "default_unit": "项用途",
        "allowed_groups": ["工作/专业", "内容创作", "生活/日常", "学习/研究"],
        "color": "#D9465F",
        "colorLight": "#F47C90",
        "colorDark": "#A3243B",
        "angleDeg": -126,
        "dist": 252,
    },
    {
        "id": "tools",
        "label": "工具",
        "default_unit": "项工具",
        "allowed_groups": ["技能/插件库", "外部服务 (MCP)", "本机命令行/脚本", "协同 Agent/分身", "定时与自动任务"],
        "color": "#2E6BE6",
        "colorLight": "#6A9BFF",
        "colorDark": "#1947A8",
        "angleDeg": -62,
        "dist": 262,
    },
    {
        "id": "models",
        "label": "模型",
        "default_unit": "个模型",
        "allowed_groups": ["官方会员", "官方 API", "第三方中转", "路由/反代网关", "本地模型", "多模态/专项"],
        "color": "#D97706",
        "colorLight": "#FBBF24",
        "colorDark": "#B45309",
        "angleDeg": -2,
        "dist": 256,
    },
    {
        "id": "hardware",
        "label": "硬件",
        "default_unit": "台设备",
        "allowed_groups": ["主力宿主", "跨机控制", "智能家居/外设", "手机/平板"],
        "color": "#0F9488",
        "colorLight": "#5EEAD4",
        "colorDark": "#115E59",
        "angleDeg": 58,
        "dist": 266,
    },
    {
        "id": "entry",
        "label": "入口",
        "default_unit": "路入口",
        "allowed_groups": ["IM 软件", "官方电脑端", "终端/IDE", "手机端", "网页/其他"],
        "color": "#15803D",
        "colorLight": "#4ADE80",
        "colorDark": "#166534",
        "angleDeg": 118,
        "dist": 258,
    },
    {
        "id": "memory",
        "label": "记忆",
        "default_unit": "个记忆源",
        "allowed_groups": ["内置记忆", "外接记忆库", "本地知识/文档库"],
        "color": "#6D28D9",
        "colorLight": "#A78BFA",
        "colorDark": "#4C1D95",
        "angleDeg": 176,
        "dist": 254,
    },
]

# 隐私脱敏检测规则（防止把邮箱、IP、Token、本地绝对路径、手机号晒进公开图片）
SENSITIVE_PATTERNS = [
    ("邮箱地址", re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9-.]+")),
    ("IPv4 地址", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("API Key / Token", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|xox[baprs]-[0-9A-Za-z-]{10,}|AKIA[0-9A-Z]{16})\b")),
    ("本地绝对路径", re.compile(r"(?:/Users/|/home/|/data/|[A-Za-z]:\\Users\\|[A-Za-z]:\\Program)", re.IGNORECASE)),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
]


def scan_sensitive(obj: Any, path: str = "") -> list[tuple[str, str, str]]:
    hits: list[tuple[str, str, str]] = []
    if isinstance(obj, str):
        for kind, pat in SENSITIVE_PATTERNS:
            m = pat.search(obj)
            if m:
                hits.append((path, kind, m.group(0)))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(scan_sensitive(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            hits.extend(scan_sensitive(v, f"{path}[{idx}]"))
    return hits


def load_tag_library() -> tuple[dict[str, str], list[str]]:
    data = json.loads(TAG_LIB_PATH.read_text(encoding="utf-8"))
    name_to_cat = {t["name"]: t["category"] for t in data["tags"]}
    all_names = list(name_to_cat.keys())
    return name_to_cat, all_names


def select_tags(raw_tags: list[str], name_to_cat: dict[str, str], all_names: list[str], seed: int | None) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    cleaned = []
    seen = set()
    for t in raw_tags:
        s = str(t).strip().lstrip("#")
        if s and s not in seen:
            seen.add(s)
            cleaned.append(s)

    if not cleaned:
        raise ValueError("top10_tags 不能为空，请至少从 tags/tag_library.json 中选择 5~10 个标签。")

    invalid = [w for w in cleaned if w not in name_to_cat]
    if invalid:
        lines = ["以下标签不在官方 201 词库 (tags/tag_library.json) 中，请原字选用库内标签："]
        for bad in invalid:
            suggestions = difflib.get_close_matches(bad, all_names, n=3, cutoff=0.35)
            hint = f"（相近词：{' / '.join(suggestions)}）" if suggestions else ""
            lines.append(f"  - {bad}{hint}")
        raise ValueError("\n".join(lines))

    # 检查同大类数量与资历类数量（给出提醒但不阻断）
    cat_counts: dict[str, list[str]] = {}
    for w in cleaned:
        cat_counts.setdefault(name_to_cat[w], []).append(w)
    for cat, words in cat_counts.items():
        if cat == "资历与兜底" and len(words) > 1:
            warnings.append(f"提示：「资历与兜底」类选了 {len(words)} 个（{'、'.join(words)}），建议最多 1 个。")
        elif len(words) > 2:
            warnings.append(f"提示：「{cat}」类选了 {len(words)} 个（{'、'.join(words)}），建议同一大类最多 2 个。")

    if len(cleaned) <= 5:
        return cleaned, warnings

    # 最终抽签规则：保底第 1 名 + 第 2~N 名真随机抽 4 个 + 按原契合度排回顺序
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    top1 = cleaned[0]
    rest = cleaned[1:10]  # 最多取前 10 名候选
    picked_rest = rng.sample(rest, min(4, len(rest)))
    picked_set = {top1, *picked_rest}
    final_tags = [w for w in cleaned[:10] if w in picked_set]
    return final_tags, warnings


def normalize_item(item: dict[str, Any], valid_ids: set[str]) -> dict[str, Any]:
    label = str(item.get("label", "")).strip()
    if not label:
        raise ValueError("存在缺少 label 的节点项。")
    weight = item.get("weight", item.get("flow", 50))
    try:
        flow = max(15, min(100, int(round(float(weight)))))
    except (TypeError, ValueError):
        flow = 50

    out: dict[str, Any] = {"label": label, "flow": flow}
    if item.get("id"):
        nid = str(item["id"]).strip()
        out["id"] = nid
        valid_ids.add(nid)
    extra = item.get("extra_dots", item.get("extraDots", 0))
    try:
        extra_int = max(0, min(30, int(extra)))
    except (TypeError, ValueError):
        extra_int = 0
    if extra_int > 0:
        out["extraDots"] = extra_int

    children_raw = item.get("children") or []
    if children_raw:
        children = []
        for ch in children_raw:
            if isinstance(ch, str):
                children.append({"label": ch.strip(), "flow": 35})
            elif isinstance(ch, dict) and str(ch.get("label", "")).strip():
                children.append(normalize_item(ch, valid_ids))
        if children:
            out["children"] = children
    return out


def calc_sector_score(groups: list[dict[str, Any]]) -> float:
    score = 0.0
    for g in groups:
        for it in g["items"]:
            score += it["flow"] + it.get("extraDots", 0) * 6
            for ch in it.get("children", []):
                score += ch["flow"] * 0.45 + ch.get("extraDots", 0) * 3
    return score


def _collect_leaf_labels(item: dict[str, Any], acc: set[str]) -> int:
    """递归收集最底层叶子节点名称（去重）并返回本子树 extraDots 总和。"""
    dots = int(item.get("extraDots", 0) or 0)
    children = item.get("children") or []
    if not children:
        lbl = str(item.get("label", "")).strip()
        if lbl:
            acc.add(lbl.lower())
        return dots
    for ch in children:
        dots += _collect_leaf_labels(ch, acc)
    return dots


def calc_auto_hero_count(sid: str, groups_out: list[dict[str, Any]]) -> int:
    """按统一零作弊规则自动计算每个大区的一级计数（彻底忽略手填数字）。"""
    if sid in ("entry", "memory"):
        seen: set[str] = set()
        for g in groups_out:
            for it in g["items"]:
                lbl = str(it.get("label", "")).strip()
                if lbl:
                    seen.add(lbl.lower())
        return len(seen)

    if sid in ("usage", "tools", "hardware"):
        leaves: set[str] = set()
        total_dots = 0
        for g in groups_out:
            for it in g["items"]:
                total_dots += _collect_leaf_labels(it, leaves)
        return len(leaves) + total_dots

    if sid == "models":
        model_leaves: set[str] = set()
        for g in groups_out:
            if g["label"] == "路由/反代网关":
                continue
            for it in g["items"]:
                _collect_leaf_labels(it, model_leaves)
        return len(model_leaves)

    return sum(len(g["items"]) for g in groups_out)


def build_render_data(raw: dict[str, Any], seed: int | None) -> tuple[dict[str, Any], list[str]]:
    agent = raw.get("agent") or {}
    name = str(agent.get("name", "")).strip()
    if not name:
        raise ValueError("agent.name 不能为空，请填写 Agent 名字。")
    framework = str(agent.get("framework", "AI AGENT")).strip() or "AI AGENT"

    age_days_raw = agent.get("age_days")
    age_text_override = str(agent.get("age_text", "")).strip()
    if age_text_override:
        age_text = age_text_override
        age_days = int(age_days_raw) if isinstance(age_days_raw, (int, float)) else 0
    elif isinstance(age_days_raw, (int, float)) and int(age_days_raw) > 0:
        age_days = int(age_days_raw)
        age_text = f"{age_days} 天"
    else:
        age_days = 0
        age_text = "初见面"

    name_to_cat, all_names = load_tag_library()
    raw_tags = raw.get("top10_tags") or raw.get("tags") or []
    final_tags, warnings = select_tags(raw_tags, name_to_cat, all_names, seed)

    sectors_raw = raw.get("sectors") or {}
    if not isinstance(sectors_raw, dict):
        raise ValueError("sectors 必须是一个对象，键名从 usage/tools/models/hardware/entry/memory 中选择。")

    valid_ids: set[str] = set()
    active_entries: list[tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], float]] = []
    invalid_group_errors: list[str] = []

    for spec in SECTOR_SPECS:
        sid = spec["id"]
        allowed = spec["allowed_groups"]
        sec = sectors_raw.get(sid)
        if not sec or not isinstance(sec, dict):
            continue
        merged_groups: dict[str, list[dict[str, Any]]] = {}
        for grp in sec.get("groups") or []:
            g_label = str(grp.get("label", "")).strip()
            if not g_label:
                continue
            if g_label not in allowed:
                invalid_group_errors.append(
                    f"  - {sid}({spec['label']}) 中出现未授权二级分组「{g_label}」，仅允许：{' / '.join(allowed)}"
                )
                continue
            raw_items = grp.get("items") or []
            items_out = []
            for it in raw_items:
                if isinstance(it, str) and it.strip():
                    items_out.append({"label": it.strip(), "flow": 50})
                elif isinstance(it, dict) and str(it.get("label", "")).strip():
                    items_out.append(normalize_item(it, valid_ids))
            if items_out:
                merged_groups.setdefault(g_label, []).extend(items_out)
        groups_out = [{"label": lbl, "items": merged_groups[lbl]} for lbl in allowed if lbl in merged_groups]
        if groups_out:
            score = calc_sector_score(groups_out)
            active_entries.append((spec, sec, groups_out, score))

    if invalid_group_errors:
        raise ValueError(
            "以下二级分组不在官方白名单内，请严格按 PROMPT.md 中的锁定名称填写：\n"
            + "\n".join(invalid_group_errors)
        )

    if not active_entries:
        raise ValueError("sectors 中没有任何有效内容，请至少填写 1 个大区（如 usage / tools / models）。")

    # 计算每个大区的半径比例 (0.78 ~ 1.00) 与扇形角度
    scores = [e[3] for e in active_entries]
    min_s, max_s = min(scores), max(scores)
    n_active = len(active_entries)

    categories_out = []
    for idx, (spec, sec, groups_out, score) in enumerate(active_entries):
        if max_s > min_s:
            ratio = 0.78 + 0.22 * ((score - min_s) / (max_s - min_s))
        else:
            ratio = 0.90

        # 6 个区全有则沿用精调黄金角度；少于 6 个区则按对称角度分布，天生避开左上/右上角
        ANGLE_PRESETS = {
            1: [-90.0],
            2: [180.0, 0.0],
            3: [-90.0, 30.0, 150.0],
            4: [-90.0, 0.0, 90.0, 180.0],
            5: [-90.0, -18.0, 54.0, 126.0, 198.0],
        }
        if n_active == 6:
            angle_deg = spec["angleDeg"]
        else:
            angle_deg = ANGLE_PRESETS[n_active][idx]

        auto_count = calc_auto_hero_count(spec["id"], groups_out)
        hero_num = str(auto_count)
        hero_unit = spec["default_unit"]
        stat_text = f"{hero_num} {hero_unit}"

        categories_out.append({
            "id": spec["id"],
            "label": spec["label"],
            "heroNum": hero_num,
            "heroUnit": hero_unit,
            "stat": stat_text,
            "radiusRatio": round(ratio, 3),
            "color": spec["color"],
            "colorLight": spec["colorLight"],
            "colorDark": spec["colorDark"],
            "angleDeg": angle_deg,
            "dist": spec["dist"],
            "groups": groups_out,
        })

    # 过滤有效跨区连线与同区连线
    cross_links_out = []
    for pair in raw.get("cross_links") or []:
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            a, b = str(pair[0]).strip(), str(pair[1]).strip()
            if a in valid_ids and b in valid_ids and a != b:
                cross_links_out.append([a, b])

    intra_links_out = []
    for pair in raw.get("intra_links") or []:
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            a, b = str(pair[0]).strip(), str(pair[1]).strip()
            if a in valid_ids and b in valid_ids and a != b:
                intra_links_out.append([a, b])

    data = {
        "center": {
            "id": "root",
            "product": framework,
            "name": name,
            "framework": framework,
            "label": f"{framework} ({name})",
            "x": 1220,
            "y": 1020,
            "r": 102,
        },
        "profile": {
            "name": name,
            "ageDays": age_days,
            "ageText": age_text,
            "tags": final_tags,
        },
        "categories": categories_out,
        "crossLinks": cross_links_out,
        "intraLinks": intra_links_out,
    }
    return data, warnings


def find_browser(explicit_path: str | None = None) -> tuple[str | None, str | None]:
    """返回 (browser_path, error_msg)。优先顺序：--browser > 环境变量 > PATH > 常见路径 > Playwright/Puppeteer 缓存。"""
    if explicit_path:
        expanded = os.path.expanduser(explicit_path)
        if os.path.isfile(expanded):
            return expanded, None
        found = shutil.which(expanded)
        if found:
            return found, None
        return None, f"指定的浏览器路径不存在或不可执行：{explicit_path}"

    for env_key in (
        "CHROME_PATH",
        "CHROMIUM_PATH",
        "BROWSER_PATH",
        "PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH",
        "PUPPETEER_EXECUTABLE_PATH",
    ):
        val = os.environ.get(env_key, "").strip()
        if not val:
            continue
        expanded = os.path.expanduser(val)
        if os.path.isfile(expanded):
            return expanded, None
        found = shutil.which(expanded)
        if found:
            return found, None

    candidates = [
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "chrome",
        "microsoft-edge",
        "microsoft-edge-stable",
        "msedge",
        "brave-browser",
        "brave",
    ]
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found, None

    home = Path.home()
    extra_paths = [
        # Linux 常见路径
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
        "/opt/google/chrome/chrome",
        "/usr/local/bin/google-chrome",
        "/usr/local/bin/chromium",
        "/usr/local/bin/chrome",
        str(home / ".local" / "bin" / "google-chrome"),
        str(home / ".local" / "bin" / "chromium"),
        str(home / ".local" / "bin" / "chrome"),
        # macOS 常见路径
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        # Windows 常见路径
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        extra_paths.extend([
            str(Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"),
            str(Path(local_app_data) / "Chromium" / "Application" / "chrome.exe"),
        ])

    for p in extra_paths:
        if os.path.isfile(p):
            return p, None

    # 无桌面服务器常见的 Playwright / Puppeteer 内置 Chromium 缓存探测
    playwright_roots: list[Path] = []
    pw_env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
    if pw_env and pw_env != "0":
        playwright_roots.append(Path(os.path.expanduser(pw_env)))
    playwright_roots.extend([
        home / ".cache" / "ms-playwright",
        home / "Library" / "Caches" / "ms-playwright",
    ])
    if local_app_data:
        playwright_roots.append(Path(local_app_data) / "ms-playwright")

    pw_globs = [
        "chromium-*/chrome-linux/chrome",
        "chromium-*/chrome-linux64/chrome",
        "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
        "chromium-*/chrome-win*/chrome.exe",
    ]
    for root in playwright_roots:
        if not root.is_dir():
            continue
        for pat in pw_globs:
            matches = sorted(root.glob(pat), reverse=True)
            for m in matches:
                if m.is_file():
                    return str(m), None

    puppeteer_root = home / ".cache" / "puppeteer"
    if puppeteer_root.is_dir():
        for pat in (
            "chrome/*/chrome-linux*/chrome",
            "chrome/*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chrome/*/chrome-win*/chrome.exe",
        ):
            matches = sorted(puppeteer_root.glob(pat), reverse=True)
            for m in matches:
                if m.is_file():
                    return str(m), None

    return None, "未检测到本机 Chrome / Edge / Chromium（可用 --browser <路径> 或设置 CHROME_PATH 环境变量指定）"


def export_png(html_path: Path, png_path: Path, browser_path: str | None = None) -> tuple[bool, str]:
    browser, err = find_browser(browser_path)
    if not browser:
        return False, err or "未检测到本机 Chrome / Edge / Chromium"

    file_url = html_path.resolve().as_uri() + "?headless=1"
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        "--window-size=1600,1280",
        "--force-device-scale-factor=2",
        "--virtual-time-budget=4500",
        f"--screenshot={png_path.resolve()}",
        file_url,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
    except Exception as exc:
        return False, f"调用无头浏览器失败：{exc}"

    if res.returncode == 0 and png_path.exists() and png_path.stat().st_size > 10_000:
        return True, browser
    return False, f"无头截图退出码 {res.returncode}：{res.stderr.decode('utf-8', errors='ignore')[:200]}"


def main() -> int:
    parser = argparse.ArgumentParser(description="根据纯文字填空 JSON 生成 Agent 能力全景图")
    parser.add_argument("input_json", help="Agent 填好的 JSON 文件路径（如 my_agent.json）")
    parser.add_argument("--out", default="", help="输出文件前缀（不含扩展名），默认 output/<agent名>_map")
    parser.add_argument("--seed", type=int, default=None, help="可选随机种子（用于复现抽签结果；不传则真随机）")
    parser.add_argument("--browser", "--chrome", dest="browser", default=None, help="手动指定 Chrome/Chromium/Edge 可执行文件路径（也可用 CHROME_PATH 环境变量）")
    parser.add_argument("--no-png", action="store_true", help="只生成 HTML，不调用无头浏览器导 PNG")
    parser.add_argument("--allow-sensitive", action="store_true", help="跳过隐私敏感词拦截（仅在确认误报时使用）")
    args = parser.parse_args()

    in_path = Path(args.input_json)
    if not in_path.exists():
        print(f"[错误] 找不到输入文件：{in_path}", file=sys.stderr)
        return 1

    try:
        raw = json.loads(in_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"[错误] JSON 格式有误：{exc}", file=sys.stderr)
        return 1

    # 1. 隐私脱敏校验
    if not args.allow_sensitive:
        hits = scan_sensitive(raw)
        if hits:
            print("[拦截] 检测到疑似隐私敏感信息，已中止生成（请脱敏后重试）：", file=sys.stderr)
            for p, kind, val in hits:
                masked = val[:4] + "***" if len(val) > 6 else "***"
                print(f"  - {p} 命中「{kind}」({masked})", file=sys.stderr)
            return 1

    # 2. 校验数据 + 词库验词 + 真随机抽签 + 自动视觉计算
    try:
        render_data, warnings = build_render_data(raw, args.seed)
    except ValueError as exc:
        print(f"[校验失败] {exc}", file=sys.stderr)
        return 1

    for w in warnings:
        print(f"[提示] {w}")

    # 3. 写入 HTML
    if args.out:
        out_prefix = Path(args.out)
    else:
        safe_name = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", render_data["profile"]["name"]).strip("_") or "agent"
        out_prefix = ROOT_DIR / "output" / f"{safe_name}_map"
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    html_path = out_prefix.with_suffix(".html")
    png_path = out_prefix.with_suffix(".png")

    tmpl = TEMPLATE_PATH.read_text(encoding="utf-8")
    page_title = f"{render_data['profile']['name']} · {render_data['center']['framework']} — Agent 能力全景图"
    data_json_str = json.dumps(render_data, ensure_ascii=False, indent=2)
    out_html = tmpl.replace("__PAGE_TITLE__", page_title).replace("__DATA_JSON__", data_json_str)
    html_path.write_text(out_html, encoding="utf-8")

    print(f"[成功] 已生成交互网页：{html_path}")
    print(f"[标签] 本次抽中 5 个标签：{' · '.join('#' + t for t in render_data['profile']['tags'])}")
    print(f"[大区] 共启用 {len(render_data['categories'])} 个大区：{' / '.join(c['label'] for c in render_data['categories'])}")

    # 4. 导出高清 PNG
    if not args.no_png:
        ok, info = export_png(html_path, png_path, browser_path=args.browser)
        if ok:
            size_kb = png_path.stat().st_size / 1024
            print(f"[成功] 已导出高清 PNG：{png_path} ({size_kb:.0f} KB, 浏览器: {info})")
        else:
            print(f"[兜底] 未自动生成 PNG（{info}）。请直接用浏览器打开 {html_path}，点击右下角「保存高清 PNG」即可。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
