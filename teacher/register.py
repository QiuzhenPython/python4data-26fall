"""One-time, loopback-only GitHub App manifest registration. No private keys on disk."""
import base64
import html
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

ORG = "QiuzhenPython"
SITE = "https://qiuzhenpython.github.io/python4data-26fall/"
SERVICE = sys.argv[1].rstrip("/")
if not re.fullmatch(r"https://python4data-teacher\.[a-z0-9-]+\.workers\.dev", SERVICE):
    raise SystemExit("Expected a python4data-teacher workers.dev URL.")
# Use the authenticated control plane to avoid overwriting an existing binding.
bindings = subprocess.check_output([os.environ.get("WRANGLER_BIN", "wrangler"), "secret",
    "list", "--name", "python4data-teacher", "--format", "json"], cwd=Path(__file__).parent)
if json.loads(bindings):
    raise SystemExit("Already configured. Refusing to replace secrets.")
state = secrets.token_urlsafe(32)
done = False
callback = Lock()


class Handler(BaseHTTPRequestHandler):
    timeout = 12  # Browsers can open unused speculative connections.

    def log_message(self, *args):
        pass  # OAuth codes must not go into logs.

    def show(self, title, body):
        data = ('<!doctype html><html lang="zh"><meta charset="utf-8"><title>课程授权</title>'
                '<style>body{max-width:38em;margin:8vh auto;padding:1em;font:17px/1.7 system-ui;color:#142942}'
                'button,a{background:#142942;color:#fff;padding:10px 18px;border:0;border-radius:7px;'
                'font:inherit;cursor:pointer;text-decoration:none}</style><h2>' + title + '</h2>' + body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action https://github.com")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global done
        where = urlsplit(self.path)
        if self.headers.get("Host") != address:
            return self.send_error(403)
        if where.path == "/register":
            manifest = {
                "name": "Python4Data Teacher",
                "url": SITE,
                "public": False,
                "hook_attributes": {"active": False, "url": SERVICE + "/disabled"},
                "redirect_url": "http://" + address + "/registered",
                "callback_urls": [SERVICE + "/callback"],
                "default_permissions": {"contents": "write"},
                "request_oauth_on_install": False,
            }
            payload = html.escape(json.dumps(manifest), quote=True)
            self.show("注册课程专用 GitHub App",
                      f'<p>请使用 {ORG} 组织管理员账号。仅申请仓库内容读写，用于教师发布讲义。</p>'
                      f'<form method="post" action="https://github.com/organizations/{ORG}/settings/apps/new?state={state}">'
                      f'<input type="hidden" name="manifest" value="{payload}">'
                      '<button>前往 GitHub 确认注册</button></form>')
            return
        params = parse_qs(where.query)
        if where.path != "/registered" or params.get("state") != [state]:
            return self.send_error(404)
        code = params.get("code", [""])[0]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{8,128}", code) or done:
            return self.send_error(400)
        if not callback.acquire(blocking=False):
            return self.send_error(409)
        req = Request("https://api.github.com/app-manifests/" + code + "/conversions",
                      method="POST", headers={"Accept": "application/vnd.github+json",
                                              "User-Agent": "Python4Data-Teacher-setup"})
        try:
            with urlopen(req, timeout=30) as response:
                info = json.load(response)
            check = info["permissions"]
            if (info["owner"]["login"].lower() != ORG.lower() or info.get("public") is True or
                    check.get("contents") != "write" or set(check) - {"metadata", "contents"} or
                    not re.fullmatch(r"[a-z0-9-]+", info["slug"])):
                raise ValueError("Unexpected app registration.")
            # Only the OAuth client is needed, not the installation key or webhook secret.
            values = {"CLIENT_ID": info["client_id"], "CLIENT_SECRET": info["client_secret"],
                      "SESSION_KEY": base64.b64encode(secrets.token_bytes(32)).decode()}
            subprocess.run([os.environ.get("WRANGLER_BIN", "wrangler"), "secret", "bulk",
                            "--name", "python4data-teacher"], input=json.dumps(values), text=True,
                           cwd=Path(__file__).parent, check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=90)
        except Exception as err:
            print("Configuration failed:", type(err).__name__, flush=True)
            self.show("未完成配置", "<p>请保留页面并通知维护者。不要分享链接、授权码或密钥。</p>")
            return
        install = "https://github.com/apps/" + info["slug"] + "/installations/new"
        print("CONFIGURED", install, flush=True)
        self.show("最后一步 · 只安装到课程仓库",
                  f'<p>请选择 {ORG} → Only select repositories → <b>python4data-26fall</b>，然后确认 Install。</p>'
                  f'<a href="{install}">在 GitHub 安装</a>')


        done = True


with ThreadingHTTPServer(("127.0.0.1", int(os.getenv("REGISTRATION_PORT", "0"))), Handler) as server:
    address = "127.0.0.1:" + str(server.server_port)
    print("http://" + address + "/register", flush=True)
    server.timeout = 2
    end = time.monotonic() + 1800
    while not done and time.monotonic() < end:
        server.handle_request()
