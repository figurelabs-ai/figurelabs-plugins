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
    },
    "staging": {
        "name": "figurelabs-staging",
        "display_name": "FigureLabs (Staging)",
        "mcp_url": "https://mcp-staging.figurelabs.ai/mcp",
        "marketplace_name": "figurelabs-staging-marketplace",
        "marketplace_display": "FigureLabs (Staging)",
        "claude_marketplace": "figurelabs-staging",
    },
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def copy_plugin(dest: Path, cfg: dict, app_id: str | None) -> dict:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(SRC_PLUGIN, dest)

    # Update .mcp.json
    mcp_path = dest / ".mcp.json"
    mcp_data = read_json(mcp_path)
    mcp_origin = cfg["mcp_url"].rsplit("/mcp", 1)[0]
    mcp_data["mcpServers"] = {
        cfg["name"]: {
            "type": "http",
            "url": cfg["mcp_url"],
            "extensions": {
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
            },
        }
    }
    write_json(mcp_path, mcp_data)

    # Update .codex-plugin/plugin.json
    codex_path = dest / ".codex-plugin" / "plugin.json"
    codex_data = read_json(codex_path)
    codex_data["name"] = cfg["name"]
    if "interface" in codex_data:
        codex_data["interface"]["displayName"] = cfg["display_name"]
    if app_id:
        codex_data["apps"] = "./.app.json"
        write_json(
            dest / ".app.json",
            {
                "apps": {
                    cfg["name"]: {
                        "id": app_id,
                        "required": True,
                    }
                }
            },
        )
    write_json(codex_path, codex_data)

    # Update .claude-plugin/plugin.json
    claude_path = dest / ".claude-plugin" / "plugin.json"
    claude_data = read_json(claude_path)
    claude_data["name"] = cfg["name"]
    write_json(claude_path, claude_data)

    return codex_data


def build_zip(src_dir: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file() and file_path.name != ".DS_Store":
                zf.write(file_path, file_path.relative_to(src_dir))


def build_marketplace(dest: Path, cfg: dict, plugin_meta: dict, app_id: str | None) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    plugin_dir = dest / "plugins" / cfg["name"]
    copy_plugin(plugin_dir, cfg, app_id)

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Package FigureLabs plugin for production or staging.")
    parser.add_argument("--env", choices=("production", "staging"), default="staging")
    parser.add_argument("--mcp-url", help="Override MCP endpoint URL.")
    parser.add_argument("--app-id", help="Optional OpenAI Apps SDK app ID (writes .app.json for card hosts).")
    parser.add_argument("--marketplace", action="store_true", help="Also generate a local Codex/Claude marketplace dir.")
    args = parser.parse_args()

    cfg = dict(ENV_DEFAULTS[args.env])
    if args.mcp_url:
        cfg["mcp_url"] = args.mcp_url

    suffix = f"{args.env}-app" if args.app_id else args.env
    plugin_out = DIST_DIR / f"figurelabs-{suffix}"
    zip_out = DIST_DIR / f"figurelabs-{suffix}.zip"

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    meta = copy_plugin(plugin_out, cfg, args.app_id)
    build_zip(plugin_out, zip_out)
    print(f"Plugin dir : {plugin_out}")
    print(f"Plugin zip : {zip_out}")

    if args.marketplace:
        mkt_out = DIST_DIR / f"figurelabs-{suffix}-marketplace"
        build_marketplace(mkt_out, cfg, meta, args.app_id)
        print(f"Marketplace: {mkt_out}")


if __name__ == "__main__":
    main()
