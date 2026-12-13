#!/usr/bin/env python3
"""通过橙客插件自带的 stdio MCP 服务直接调用工具。

用途：当前会话没有注册 oranleads_* 工具时的降级通道，功能与原工具一致。
优先使用客户端注册的原生工具；本脚本只要求橙客插件已安装并生成 mcp-config.json。

用法：
  python3 scripts/call.py --list
  python3 scripts/call.py <tool_name> '<json-args>'
  python3 scripts/call.py <tool_name> --args-file args.json [--request-id <uuid>]
  python3 scripts/call.py <tool_name> --stdin [--request-id <uuid>]
"""

import glob
import json
import os
import subprocess
import sys
import uuid

for stream in (sys.stdin, sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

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


def parse_cli(argv):
    tool = None
    raw_args = None
    args_file = None
    use_stdin = False
    request_id = None
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--list":
            return {"list": True}
        if tok == "--stdin":
            use_stdin = True
            i += 1
        elif tok == "--args-file" and i + 1 < len(argv):
            args_file = argv[i + 1]
            i += 2
        elif tok == "--request-id" and i + 1 < len(argv):
            request_id = argv[i + 1]
            i += 2
        elif tool is None:
            tool = tok
            i += 1
        elif raw_args is None:
            raw_args = tok
            i += 1
        else:
            raise SystemExit(f"未知参数：{tok}\n{__doc__}")
    if not tool:
        raise SystemExit(__doc__)
    if args_file:
        with open(args_file, encoding="utf-8-sig") as f:
            args = json.load(f)
    elif use_stdin:
        text = sys.stdin.read().strip()
        args = json.loads(text) if text else {}
    elif raw_args is not None:
        args = json.loads(raw_args)
    else:
        args = {}
    return {"list": False, "tool": tool, "args": args, "request_id": request_id or str(uuid.uuid4())}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    parsed = parse_cli(sys.argv[1:])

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
        encoding="utf-8",
        errors="replace",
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

        if parsed["list"]:
            send({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
            result = wait_for(1)
            for tool in result.get("tools", []):
                print(tool["name"], "|", (tool.get("description") or "").split("\n")[0][:80])
            return

        send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": parsed["tool"], "arguments": parsed["args"], "_meta": {"requestId": parsed["request_id"]}},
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