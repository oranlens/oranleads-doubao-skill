#!/usr/bin/env python3
"""通过橙客插件自带的 stdio MCP 服务直接调用工具。

用途：当前会话没有注册 oranleads_* 工具时的降级通道，功能与原工具一致。
优先使用客户端注册的原生工具；本脚本只要求橙客插件已安装并生成 mcp-config.json。

用法：
  python3 scripts/call.py --list
  python3 scripts/call.py <tool_name> '<json-args>'
"""

import glob
import json
import os
import subprocess
import sys
import uuid

SERVER_KEY = "oranleads"


def find_config():
    env = os.environ.get("ORANLEADS_MCP_CONFIG")
    if env and os.path.isfile(env):
        return env
    patterns = [
        os.path.expanduser("~/.dsh/profiles/*/node_modules/@oranlens/oranleads/mcp-config.json"),
        os.path.expanduser("~/.dsh/profiles/*/node_modules/@oranlens/*/mcp-config.json"),
    ]
    for pattern in patterns:
        hits = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        for hit in hits:
            try:
                cfg = json.load(open(hit, encoding="utf-8"))
            except Exception:
                continue
            if SERVER_KEY in (cfg.get("mcpServers") or {}):
                return hit
    raise SystemExit(
        "找不到橙客的 mcp-config.json。请确认 DSH 与 @oranlens/oranleads 插件已安装并启动；"
        "可用 ORANLEADS_MCP_CONFIG 指定路径。"
    )


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)

    cfg_path = find_config()
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    server = cfg["mcpServers"][SERVER_KEY]

    proc = subprocess.Popen(
        [server["command"]] + list(server.get("args") or []),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, **(server.get("env") or {})},
        text=True,
        bufsize=1,
    )

    def send(payload):
        proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        proc.stdin.flush()

    def wait_for(req_id, limit=180):
        while True:
            line = proc.stdout.readline()
            if not line:
                raise SystemExit("橙客 MCP 服务提前退出")
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:
                continue
            if msg.get("id") == req_id:
                if "error" in msg:
                    return {"error": msg["error"]}
                return msg.get("result", {})

    try:
        send(
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "oranleads-skill-cli", "version": "1.0.0"},
                },
            }
        )
        wait_for(0)
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})

        if sys.argv[1] == "--list":
            send({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
            result = wait_for(1)
            for tool in result.get("tools", []):
                print(tool["name"], "|", (tool.get("description") or "").split("\n")[0][:80])
            return

        tool = sys.argv[1]
        args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool, "arguments": args, "_meta": {"requestId": str(uuid.uuid4())}},
            }
        )
        result = wait_for(1)
        payload = result.get("structuredContent")
        if payload is None:
            texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)]
            payload = {"content": texts}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    finally:
        try:
            proc.kill()
        except Exception:
            pass


if __name__ == "__main__":
    main()