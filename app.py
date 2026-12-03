#!/usr/bin/env python3
"""Codex Accounts GUI — a window for the `codex-accounts` CLI.

Requires: https://github.com/wikty/codex-accounts (MIT)
This project only adds a GUI; all account logic lives in that CLI.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import webview

HOME = Path.home()
ACCOUNTS_DIR = Path(os.environ.get("CODEX_ACCOUNTS_HOME", HOME / ".codex-accounts"))
BIN = Path(
    os.environ.get("CODEX_ACCOUNTS_BIN")
    or shutil.which("codex-accounts")
    or (HOME / ".local/bin/codex-accounts")
)
ENV = {
    **os.environ,
    "PATH": f"{HOME}/.local/bin:{HOME}/.opencode/bin:" + os.environ.get("PATH", ""),
}


# ---------------- data layer ----------------

def _decode(tok: str) -> dict:
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p))
    except Exception:
        return {}


def _token_exp(auth: Path) -> str:
    try:
        claims = _decode((json.load(open(auth)).get("tokens") or {}).get("id_token", ""))
        exp = claims.get("exp")
        if exp:
            return dt.datetime.fromtimestamp(exp).strftime("%m-%d %H:%M")
    except Exception:
        pass
    return ""


def read_accounts() -> list[dict]:
    out = []
    if not ACCOUNTS_DIR.exists():
        return out
    for d in sorted(ACCOUNTS_DIR.iterdir()):
        if not d.is_dir():
            continue
        a = {"name": d.name, "email": "", "plan": "", "last_used": "", "exp": ""}
        auth = d / "auth.json"
        if auth.exists():
            try:
                claims = _decode((json.load(open(auth)).get("tokens") or {}).get("id_token", ""))
                a["email"] = claims.get("email", "")
                ai = claims.get("https://api.openai.com/auth") or {}
                a["plan"] = (ai.get("chatgpt_plan_type") or "").title()
            except Exception:
                pass
            a["exp"] = _token_exp(auth)
        meta = d / "meta.json"
        if meta.exists():
            try:
                a["last_used"] = json.load(open(meta)).get("last_used_at", "")
            except Exception:
                pass
        out.append(a)
    return out


def current_account() -> str:
    try:
        return (ACCOUNTS_DIR / ".current").read_text().strip()
    except Exception:
        return ""


def run_cli(*args: str, timeout: int = 120) -> tuple[int, str]:
    if not BIN.exists():
        return 127, f"找不到 codex-accounts：{BIN}\n请先 pipx install codex-accounts"
    try:
        p = subprocess.run([str(BIN), *args], capture_output=True, text=True, timeout=timeout, env=ENV)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "命令超时"
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def parse_quota(text: str) -> dict:
    res = {}
    for key, label in (("five_h", "5-hour window"), ("week", "weekly window")):
        m = re.search(label + r"(.*?)(?=\n\s*\n|\Z)", text, re.S)
        if not m:
            continue
        block = m.group(1)
        pct = re.search(r"(\d+)%", block)
        reset = re.search(r"resets\s+in\s+([0-9dhms ]+)", block)
        res[key] = {
            "pct": int(pct.group(1)) if pct else None,
            "reset": reset.group(1).strip() if reset else "",
        }
    return res


def parse_stats(text: str) -> dict:
    out = {"sessions": None, "total": None, "d7": None, "d7n": None,
           "d30": None, "d30n": None, "models": [], "recent": []}
    for key, pat in (("sessions", r"sessions\s+([\d,]+)"),
                     ("total", r"total tokens\s+([\d,]+)")):
        m = re.search(pat, text)
        if m:
            out[key] = int(m.group(1).replace(",", ""))
    m = re.search(r"last\s+7 days\s+([\d,]+)\s+\((\d+) sessions\)", text)
    if m:
        out["d7"], out["d7n"] = int(m.group(1).replace(",", "")), int(m.group(2))
    m = re.search(r"last 30 days\s+([\d,]+)\s+\((\d+) sessions\)", text)
    if m:
        out["d30"], out["d30n"] = int(m.group(1).replace(",", "")), int(m.group(2))
    sec = re.search(r"by model:(.*?)(?=recent sessions:|\Z)", text, re.S)
    if sec:
        for line in sec.group(1).strip().splitlines():
            mm = re.match(r"\s+(\S.*?)\s{2,}([\d,]+)", line)
            if mm:
                out["models"].append({"name": mm.group(1).strip(), "tokens": int(mm.group(2).replace(",", ""))})
    rsec = re.search(r"recent sessions:(.*?)\Z", text, re.S)
    if rsec:
        for line in rsec.group(1).strip().splitlines()[:12]:
            mm = re.match(r"\s+(\d{2}-\d{2} \d{2}:\d{2})\s+(.+?)\s{2,}([\d,]+)\s+(\S+)\s*$", line)
            if mm:
                out["recent"].append({
                    "time": mm.group(1), "title": mm.group(2).strip(),
                    "tokens": int(mm.group(3).replace(",", "")), "model": mm.group(4),
                })
    return out


# ---------------- bridge exposed to JS ----------------

class Api:
    def state(self):
        return {
            "accounts": read_accounts(),
            "current": current_account(),
            "bin": str(BIN),
            "missing": not BIN.exists(),
        }

    def quota(self, name: str):
        rc, out = run_cli("quota", name, timeout=90)
        if rc != 0:
            return {"ok": False, "error": out[-300:] or f"退出码 {rc}"}
        return {"ok": True, "quota": parse_quota(out)}

    def all_quotas(self):
        import concurrent.futures as cf
        names = [a["name"] for a in read_accounts()]
        result = {}

        def one(n):
            rc, out = run_cli("quota", n, timeout=90)
            return n, (parse_quota(out) if rc == 0 else None)

        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            for n, q in ex.map(one, names):
                result[n] = q
        return result

    def switch(self, name: str):
        rc, out = run_cli("use", name, timeout=300)
        return {"ok": rc == 0, "message": out[-400:] if rc else f"已切换到 {name}"}

    def save(self, name: str):
        rc, out = run_cli("save", name, timeout=300)
        return {"ok": rc == 0, "message": out[-400:]}

    def best(self):
        cur = current_account()
        qs = self.all_quotas()
        cands = []
        for n, q in qs.items():
            if not q:
                continue
            five = (q.get("five_h") or {}).get("pct")
            week = (q.get("week") or {}).get("pct")
            if five is None:
                continue
            cands.append((five, week if week is not None else 100, n))
        if not cands:
            return {"ok": False, "message": "拿不到任何账号的额度"}
        cands.sort()
        best_name, five, week = cands[0][2], cands[0][0], cands[0][1]
        if best_name == cur:
            return {"ok": True, "picked": best_name, "five": five, "week": week,
                    "switch": False, "message": "当前账号已经是最充裕的"}
        r = self.switch(best_name)
        return {"ok": True, "picked": best_name, "five": five, "week": week,
                "switch": r["ok"], "message": r["message"]}

    def stats(self, name: str):
        rc, out = run_cli("stats", name, timeout=90)
        if rc != 0:
            return {"ok": False, "error": out[-300:] or f"退出码 {rc}"}
        return {"ok": True, **parse_stats(out)}

    def open_codex(self):
        for app in ("ChatGPT", "Codex"):
            if subprocess.run(["open", "-Ra", app]).returncode == 0:
                subprocess.Popen(["open", "-a", app])
                return {"ok": True}
        return {"ok": False, "message": "没找到 Codex / ChatGPT 应用"}

    def open_dir(self):
        subprocess.Popen(["open", str(ACCOUNTS_DIR)])
        return {"ok": True}


def _decorate_app() -> None:
    """Name the process and set the Dock icon when running as a plain script."""
    try:
        from Foundation import NSBundle
        from AppKit import NSApplication, NSImage, NSProcessInfo

        NSProcessInfo.processInfo().setProcessName_("Codex Accounts")
        info = NSBundle.mainBundle().infoDictionary()
        if info is not None:
            info["CFBundleName"] = "Codex Accounts"
        icon = Path(__file__).with_name("assets") / "icon.icns"
        if icon.exists():
            NSApplication.sharedApplication().setApplicationIconImage_(
                NSImage.alloc().initWithContentsOfFile_(str(icon))
            )
    except Exception:
        pass


def main() -> None:
    _decorate_app()
    webview.create_window(
        "Codex Accounts",
        html=HTML,
        js_api=Api(),
        width=920,
        height=680,
        min_size=(760, 560),
        background_color="#0f1115",
    )
    webview.start()


HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  :root{--bg:#0f1115;--card:#171a21;--line:#252a35;--text:#e8ebf0;--dim:#8b94a7;
        --accent:#4f8cff;--ok:#35c98a;--warn:#f0a43c;--bad:#ef5b6b}
  *{box-sizing:border-box}
  body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",sans-serif;
       background:var(--bg);color:var(--text);-webkit-font-smoothing:antialiased}
  header{display:flex;align-items:center;gap:12px;padding:16px 22px;border-bottom:1px solid var(--line)}
  h1{font-size:16px;margin:0;font-weight:600}
  .tabs{display:flex;gap:4px;margin-left:14px;background:#141821;padding:3px;border-radius:9px}
  .tab{padding:5px 14px;border-radius:7px;font-size:13px;color:var(--dim);cursor:pointer;border:0;background:none}
  .tab.on{background:#232a36;color:var(--text);font-weight:600}
  .pill{padding:4px 10px;border-radius:999px;background:#1e2430;color:var(--dim);font-size:12px}
  .pill b{color:var(--text)}
  .spacer{flex:1}
  button{font:inherit;border:1px solid var(--line);background:#1c212b;color:var(--text);
         padding:7px 13px;border-radius:8px;cursor:pointer;transition:.15s}
  button:hover{background:#232a36;border-color:#333c4d}
  button.primary{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
  button:disabled{opacity:.45;cursor:default}
  main{padding:16px 22px;display:flex;flex-direction:column;gap:12px;overflow:auto;height:calc(100vh - 128px)}
  .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 18px;
        display:grid;grid-template-columns:1fr auto;gap:8px 20px;align-items:center}
  .card.cur{border-color:var(--accent);box-shadow:0 0 0 1px rgba(79,140,255,.25) inset}
  .name{font-size:15px;font-weight:600;display:flex;align-items:center;gap:8px}
  .tag{font-size:11px;padding:2px 7px;border-radius:5px;background:#20304a;color:#8fb6ff}
  .sub{color:var(--dim);font-size:12px;margin-top:2px}
  .bars{grid-column:1/2;display:flex;flex-direction:column;gap:7px;margin-top:8px}
  .bar{display:flex;align-items:center;gap:10px;font-size:12px;color:var(--dim)}
  .bar .label{width:52px}
  .track{flex:1;height:6px;background:#0c0e13;border-radius:99px;overflow:hidden}
  .fill{height:100%;border-radius:99px;transition:width .35s}
  .pct{width:110px;text-align:right;font-variant-numeric:tabular-nums}
  .right{grid-row:1/3;grid-column:2;display:flex;flex-direction:column;gap:8px;align-items:flex-end}
  footer{padding:10px 22px;display:flex;gap:10px;align-items:center;border-top:1px solid var(--line);color:var(--dim);font-size:12px}
  .empty{color:var(--dim);text-align:center;padding:50px 20px;line-height:2}
  .kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
  .kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
  .kpi .v{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}
  .kpi .k{font-size:11px;color:var(--dim);margin-top:2px}
  table{width:100%;border-collapse:collapse;font-size:12.5px}
  th{text-align:left;color:var(--dim);font-weight:500;padding:6px 8px;border-bottom:1px solid var(--line)}
  td{padding:6px 8px;border-bottom:1px solid #1c212b;font-variant-numeric:tabular-nums}
  td.t{color:var(--dim)}
  .mbar{height:5px;background:#0c0e13;border-radius:99px;overflow:hidden;width:120px}
  .mbar>div{height:100%;background:var(--accent);border-radius:99px}
  .section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
  .section h3{margin:0 0 10px;font-size:13px;font-weight:600;color:var(--dim)}
</style></head>
<body>
<header>
  <h1>Codex Accounts</h1>
  <div class="tabs">
    <button class="tab on" id="tab-acc" onclick="showTab('acc')">账号</button>
    <button class="tab" id="tab-use" onclick="showTab('use')">用量</button>
  </div>
  <div class="pill" id="cur">加载中…</div>
  <div class="spacer"></div>
  <button id="btn-best" onclick="pickBest()">切到最充裕</button>
  <button onclick="loadAll()">刷新</button>
  <button class="primary" onclick="saveCurrent()">保存当前登录</button>
</header>
<main id="view-acc"></main>
<main id="view-use" style="display:none"></main>
<footer>
  <span>切换会替换 ~/.codex 登录态，切换前请先停掉正在跑的 Codex 任务。</span>
  <div class="spacer"></div>
  <button onclick="pywebview.api.open_dir()">账号目录</button>
  <button onclick="pywebview.api.open_codex()">打开 Codex</button>
</footer>
<script>
const C={ok:'#35c98a',warn:'#f0a43c',bad:'#ef5b6b'};
const q={};
let STATE=null, TAB='acc';
const colorFor=p=>p==null?'#3a4152':p>=95?C.bad:p>=70?C.warn:C.ok;
const fmt=n=>n==null?'—':n.toLocaleString();
const fmtBig=n=>n==null?'—':n>=1e8?(n/1e8).toFixed(2)+' 亿':n>=1e4?(n/1e4).toFixed(1)+' 万':n.toLocaleString();

async function loadAll(){
  STATE = await window.pywebview.api.state();
  if(STATE.missing){
    document.getElementById('view-acc').innerHTML =
      `<div class="empty">没找到 <code>codex-accounts</code> 命令<br><br>
       先安装：<br><code>pipx install codex-accounts</code><br><br>
       当前查找路径：<code>${STATE.bin}</code></div>`;
    return;
  }
  document.getElementById('cur').innerHTML = STATE.current
    ? `当前 <b>${STATE.current}</b>` : '未选择账号';
  renderAccounts();
  if(TAB==='use') renderUsage();
  loadQuotas();
}

async function loadQuotas(){
  const names=(STATE?.accounts||[]).map(a=>a.name);
  await Promise.all(names.map(async n=>{
    const r=await window.pywebview.api.quota(n);
    if(r.ok) q[n]=r.quota;
    paintQuota(n);
  }));
}

function paintQuota(name){
  const set=(bid,tid,obj)=>{
    const b=document.getElementById(bid), t=document.getElementById(tid);
    if(!b||!t) return;
    if(!obj||obj.pct==null){ t.textContent='—'; return; }
    b.style.width=Math.min(100,obj.pct)+'%'; b.style.background=colorFor(obj.pct);
    t.textContent=obj.pct+'%'+(obj.reset?' · '+obj.reset:'');
  };
  const v=q[name];
  set('b5-'+name,'t5-'+name, v&&v.five_h);
  set('bw-'+name,'tw-'+name, v&&v.week);
}

function renderAccounts(){
  const el=document.getElementById('view-acc');
  if(!STATE.accounts.length){
    el.innerHTML=`<div class="empty">还没有保存的账号<br><br>
      先在 Codex 里登录，再点右上角「保存当前登录」</div>`;
    return;
  }
  el.innerHTML=STATE.accounts.map(a=>`
    <div class="card ${a.name===STATE.current?'cur':''}">
      <div>
        <div class="name">${a.name}
          ${a.plan?`<span class="tag">${a.plan}</span>`:''}
          ${a.name===STATE.current?'<span class="tag" style="background:#173a2c;color:#5ee0a8">当前</span>':''}
        </div>
        <div class="sub">${a.email||'—'}${a.exp?' · token 到 '+a.exp:''}</div>
        <div class="bars">
          <div class="bar"><span class="label">5 小时</span>
            <div class="track"><div class="fill" id="b5-${a.name}" style="width:0;background:#3a4152"></div></div>
            <span class="pct" id="t5-${a.name}">—</span></div>
          <div class="bar"><span class="label">本周</span>
            <div class="track"><div class="fill" id="bw-${a.name}" style="width:0;background:#3a4152"></div></div>
            <span class="pct" id="tw-${a.name}">—</span></div>
        </div>
      </div>
      <div class="right">
        ${a.name===STATE.current?'<button disabled>使用中</button>':`<button onclick="doSwitch('${a.name}')">切换</button>`}
      </div>
    </div>`).join('');
  (STATE.accounts||[]).forEach(a=>paintQuota(a.name));
}

async function renderUsage(){
  const el=document.getElementById('view-use');
  const name=STATE?.current;
  if(!name){ el.innerHTML='<div class="empty">还没有账号</div>'; return; }
  el.innerHTML='<div class="empty">统计中…</div>';
  const r=await window.pywebview.api.stats(name);
  if(!r.ok){ el.innerHTML=`<div class="empty">读取失败：${r.error||''}</div>`; return; }
  const maxT=Math.max(...(r.models||[]).map(m=>m.tokens),1);
  el.innerHTML=`
    <div class="kpis">
      <div class="kpi"><div class="v">${fmt(r.sessions)}</div><div class="k">会话数</div></div>
      <div class="kpi"><div class="v">${fmtBig(r.total)}</div><div class="k">累计 tokens</div></div>
      <div class="kpi"><div class="v">${fmtBig(r.d7)}</div><div class="k">近 7 天（${r.d7n||0} 会话）</div></div>
    </div>
    <div class="section"><h3>按模型分布</h3><table><tbody>
      ${(r.models||[]).map(m=>`<tr>
        <td style="width:170px">${m.name}</td>
        <td style="width:130px;color:var(--dim)">${fmtBig(m.tokens)}</td>
        <td><div class="mbar"><div style="width:${(m.tokens/maxT*100).toFixed(1)}%"></div></div></td>
      </tr>`).join('')||'<tr><td class="t">无数据</td></tr>'}
    </tbody></table></div>
    <div class="section"><h3>最近会话</h3>
      <table><thead><tr><th>时间</th><th>标题</th><th style="text-align:right">tokens</th><th>模型</th></tr></thead>
      <tbody>
      ${(r.recent||[]).map(x=>`<tr>
        <td class="t" style="width:110px">${x.time}</td><td>${x.title}</td>
        <td style="text-align:right;width:100px">${fmt(x.tokens)}</td>
        <td class="t" style="width:150px">${x.model}</td></tr>`).join('')||'<tr><td class="t" colspan="4">无数据</td></tr>'}
      </tbody></table></div>`;
}

function showTab(t){
  TAB=t;
  document.getElementById('tab-acc').classList.toggle('on',t==='acc');
  document.getElementById('tab-use').classList.toggle('on',t==='use');
  document.getElementById('view-acc').style.display=t==='acc'?'':'none';
  document.getElementById('view-use').style.display=t==='use'?'':'none';
  if(t==='use') renderUsage();
}

async function doSwitch(name){
  const r=await window.pywebview.api.switch(name);
  if(!r.ok) alert('切换失败：\n'+r.message);
  await loadAll();
}

async function saveCurrent(){
  const name=prompt('给当前登录的账号起个名字（例如 work / personal）：');
  if(!name) return;
  const r=await window.pywebview.api.save(name);
  if(!r.ok) alert('保存失败：\n'+r.message);
  await loadAll();
}

async function pickBest(){
  const btn=document.getElementById('btn-best');
  btn.disabled=true; btn.textContent='检测中…';
  try{
    const r=await window.pywebview.api.best();
    if(!r.ok) alert(r.message||'没有可用账号');
    else if(r.switch) alert(`已切到 ${r.picked}（5 小时用了 ${r.five}%）`);
    else alert(r.message);
  } finally { btn.disabled=false; btn.textContent='切到最充裕'; }
  await loadAll();
}

window.addEventListener('pywebviewready',()=>loadAll());
</script></body></html>
"""

if __name__ == "__main__":
    main()
