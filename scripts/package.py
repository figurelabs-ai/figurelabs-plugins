#!/usr/bin/env python3
"""Build single-source FigureLabs plugin bundles for production or staging.

Keeps tracked manifests clean for production (https://mcp.figurelabs.ai/mcp)
while generating installable Codex / Claude Code plugin zip archives and
local marketplace directories for staging (https://mcp-staging.figurelabs.ai/mcp)
from the exact same skills and metadata.
"""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_PLUGIN = ROOT / "plugins" / "figurelabs"
DIST_DIR = ROOT / "dist"

ENV_DEFAULTS = {
    "production": {
        "name": "figurelabs",
        "display_name": "FigureLabs",
        "mcp_url": "https://mcp.figurelabs.ai/mcp",
        "marketplace_name": "figurelabs-marketplace",
        "marketplace_display": "FigureLabs",
        "claude_marketplace": "figurelabs",
        # The OpenAI Plugins portal reads extensions["com.openai"].auth from an
        # uploaded .mcp.json and replaces the OAuth settings it discovered from
        # the server. Production keeps the bare URL so the reviewed MCP
        # configuration stays untouched.
        "openai_auth": False,
    },
    "staging": {
        "name": "figurelabs-staging",
        "display_name": "FigureLabs (Staging)",
        "mcp_url": "https://mcp-staging.figurelabs.ai/mcp",
        "marketplace_name": "figurelabs-staging-marketplace",
        "marketplace_display": "FigureLabs (Staging)",
        "claude_marketplace": "figurelabs-staging",
        "openai_auth": True,
    },
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def copy_plugin(dest: Path, cfg: dict) -> dict:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(SRC_PLUGIN, dest)

    # Update .mcp.json
    mcp_path = dest / ".mcp.json"
    mcp_data = read_json(mcp_path)
    mcp_origin = cfg["mcp_url"].rsplit("/mcp", 1)[0]
    server = {"type": "http", "url": cfg["mcp_url"]}
    if cfg.get("openai_auth"):
        server["extensions"] = {
            "com.openai": {
                "auth": {
                    "type": "oauth",
                    "authorizationUrl": f"{mcp_origin}/oauth/authorize",
                    "tokenUrl": f"{mcp_origin}/oauth/token",
                    "client": {
                        "mode": "cimd",
                    },
                    "resource": cfg["mcp_url"],
                    "baseScopes": ["figurelabs.mcp"],
                }
            }
        }
    mcp_data["mcpServers"] = {cfg["name"]: server}
    write_json(mcp_path, mcp_data)

    # Update .codex-plugin/plugin.json
    codex_path = dest / ".codex-plugin" / "plugin.json"
    codex_data = read_json(codex_path)
    codex_data["name"] = cfg["name"]
    codex_data.pop("apps", None)
    if "interface" in codex_data:
        codex_data["interface"]["displayName"] = cfg["display_name"]
    write_json(codex_path, codex_data)

    # Update .claude-plugin/plugin.json
    claude_path = dest / ".claude-plugin" / "plugin.json"
    claude_data = read_json(claude_path)
    claude_data["name"] = cfg["name"]
    write_json(claude_path, claude_data)

    return codex_data


def build_zip(src_dir: Path, zip_path: Path, wrap_root: str | None = None) -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file() and file_path.name != ".DS_Store":
                rel = file_path.relative_to(src_dir)
                arcname = Path(wrap_root) / rel if wrap_root else rel
                zf.write(file_path, arcname.as_posix())


def build_marketplace(dest: Path, cfg: dict, plugin_meta: dict) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    plugin_dir = dest / "plugins" / cfg["name"]
    copy_plugin(plugin_dir, cfg)

    codex_mkt = read_json(ROOT / ".agents" / "plugins" / "marketplace.json")
    codex_mkt["name"] = cfg["marketplace_name"]
    codex_mkt.setdefault("interface", {})["displayName"] = cfg["marketplace_display"]
    codex_mkt["plugins"] = [
        {
            "name": cfg["name"],
            "source": {"source": "local", "path": f"./plugins/{cfg['name']}"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Creativity",
        }
    ]
    write_json(dest / ".agents" / "plugins" / "marketplace.json", codex_mkt)

    claude_mkt = read_json(ROOT / ".claude-plugin" / "marketplace.json")
    claude_mkt["name"] = cfg["claude_marketplace"]
    claude_mkt["plugins"] = [
        {
            "name": cfg["name"],
            "source": f"./plugins/{cfg['name']}",
            "description": plugin_meta.get("description", ""),
            "category": "design",
            "homepage": "https://www.figurelabs.ai",
        }
    ]
    write_json(dest / ".claude-plugin" / "marketplace.json", claude_mkt)

    if cfg["name"] == "figurelabs-staging":
        guide = (
            "# FigureLabs (Staging) 测试插件安装说明\n\n"
            "本包不绑定任何个人账号，Mac / Windows 任何独立 ChatGPT Plus / Pro 账号均可直接安装，\n"
            "一次安装即可同时挂载 **7 个 Skill + Staging MCP 工具 + 聊天交互卡片**。\n\n"
            "## 安装步骤（Codex Desktop / ChatGPT 桌面端）\n\n"
            "1. 将压缩包解压到电脑任意固定目录（注意：安装后不要删除该目录），打开包含 `plugins` 文件夹的这一层目录并复制其本地路径。\n"
            "   - 如果之前装过旧的 `FigureLabs (Staging)` 或测试自定义 MCP，请先卸载/删除，并**临时关闭生产环境的 `FigureLabs` 插件**。\n"
            "2. 打开 Codex 左侧 **插件** → 右上角 **添加 ⌄** → 点 **`+ 添加插件市场`**（注意不要点“上传插件压缩包”）。\n"
            "3. 在 **来源 (Source)** 输入框粘贴刚才复制的本地目录路径（`Git ref` 和 `Sparse paths` 留空），点击 **添加插件市场**。\n"
            "4. 在市场列表中找到 **`FigureLabs (Staging)`**，点击 **`+` 安装**，并按提示在浏览器完成 FigureLabs 测试账号 OAuth 登录。\n"
            "5. **新开一个对话**，输入 `@FigureLabs (Staging)` 即可开始测试生图、生视频及右侧内置浏览器自动打开画布。\n"
        )
        (dest / "INSTALL-QA.md").write_text(guide, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Package FigureLabs plugin for production or staging.")
    parser.add_argument("--env", choices=("production", "staging"), default="staging")
    parser.add_argument("--mcp-url", help="Override MCP endpoint URL.")
    parser.add_argument(
        "--marketplace",
        action="store_true",
        help="Also generate a local Codex/Claude marketplace dir and shareable zip (enabled by default for staging).",
    )
    args = parser.parse_args()

    cfg = dict(ENV_DEFAULTS[args.env])
    if args.mcp_url:
        cfg["mcp_url"] = args.mcp_url

    suffix = args.env
    plugin_out = DIST_DIR / f"figurelabs-{suffix}"
    zip_out = DIST_DIR / f"figurelabs-{suffix}.zip"

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    meta = copy_plugin(plugin_out, cfg)
    build_zip(plugin_out, zip_out)
    print(f"Plugin dir : {plugin_out}")
    print(f"Plugin zip : {zip_out}")

    if args.marketplace or args.env == "staging":
        mkt_name = f"figurelabs-{suffix}-marketplace"
        mkt_out = DIST_DIR / mkt_name
        mkt_zip = DIST_DIR / f"{mkt_name}.zip"
        build_marketplace(mkt_out, cfg, meta)
        build_zip(mkt_out, mkt_zip, wrap_root=mkt_name)
        print(f"Marketplace: {mkt_out}")
        print(f"Share zip  : {mkt_zip}")


if __name__ == "__main__":
    main()
