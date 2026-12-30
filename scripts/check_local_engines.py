#!/usr/bin/env python3
"""Read-only Windows preflight for the local FreeVideo adapter; never submits jobs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def listener_for_port(port):
    script = f"""
$c = Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $c) {{ '{{}}' }} else {{
  $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
  @{{pid=$c.OwningProcess; name=$p.ProcessName; path=$p.Path}} | ConvertTo-Json -Compress
}}
"""
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
    )
    if result.returncode:
        return {"error": result.stderr.strip() or "无法读取监听进程"}
    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError:
        return {"error": "监听进程信息无法解析"}


def configured_home():
    if os.environ.get("FREEVIDEO_HOME"):
        return os.environ["FREEVIDEO_HOME"]
    config_path = Path(__file__).resolve().parents[1] / "assets" / "engines.local.json"
    if config_path.is_file():
        try:
            return read_json(config_path).get("freevideo", {}).get("home")
        except (OSError, ValueError):
            return None
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", default=configured_home(), help="FreeVideo home；也可设置 FREEVIDEO_HOME 或 assets/engines.local.json")
    args = parser.parse_args()
    if not args.home:
        parser.error("请通过 --home、FREEVIDEO_HOME 或 assets/engines.local.json 指定 FreeVideo home")
    home = Path(args.home)
    report = {"ok": False, "home": str(home), "errors": [], "checks": {}}
    installation_path = home / "launcher" / "installation.json"
    endpoint_path = home / "agent" / "endpoint.json"
    token_path = home / "agent" / "token"
    try:
        installation = read_json(installation_path)
        source = installation["source"]
        report["checks"]["active_source"] = source
    except Exception as exc:
        report["errors"].append(f"安装记录不可读：{exc}")
        source = None
    try:
        endpoint = read_json(endpoint_path)
        url = endpoint["url"].rstrip("/")
        api = endpoint.get("api", "/freevideo/agent/v1")
        endpoint_pid = endpoint.get("pid")
        report["checks"]["endpoint"] = {"url": url, "api": api, "recorded_pid": endpoint_pid}
    except Exception as exc:
        report["errors"].append(f"端点记录不可读：{exc}")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    port = urllib.parse.urlparse(url).port or 80
    listener = listener_for_port(port)
    report["checks"]["listener"] = listener
    if not listener.get("pid"):
        report["errors"].append("端点端口没有可确认的监听进程")
    elif endpoint_pid != listener.get("pid"):
        report["errors"].append("端点记录已过期：记录 PID 与当前监听进程不同，禁止直接提交")

    if not token_path.is_file():
        report["errors"].append("缺少本机 API 令牌文件")
    else:
        request = urllib.request.Request(
            url + api.rstrip("/") + "/jobs?limit=1",
            headers={"Authorization": "Bearer " + token_path.read_text(encoding="utf-8").strip()},
        )
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                report["checks"]["http_status"] = response.status
                if response.status != 200:
                    report["errors"].append(f"任务接口返回 HTTP {response.status}")
        except urllib.error.HTTPError as exc:
            report["checks"]["http_status"] = exc.code
            report["errors"].append(f"任务接口返回 HTTP {exc.code}；不得视为已连接")
        except Exception as exc:
            report["errors"].append(f"任务接口不可达：{exc}")

    report["checks"]["sd2_6"] = "由豆包工作媒体工具调用；DSH 仅生成请求文件，未配置独立 SD2.6 API"
    report["checks"]["media_submission"] = "not_attempted"
    report["ok"] = not report["errors"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
