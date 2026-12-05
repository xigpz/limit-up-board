#!/usr/bin/env python3
"""A股涨停板复盘助手 — 零依赖本地网页工具。

数据来源：东方财富涨停池/炸板池/跌停池公开接口（免 key、免登录），
指数行情走腾讯行情接口。仅供盘后复盘参考，不构成投资建议。

用法：python3 app.py [--port 8765]，浏览器打开 http://127.0.0.1:8765
"""
import argparse
import json
import time
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

UT = "7eea3edcaed734bea9cbfc24409ed989"
BASE = "https://push2ex.eastmoney.com"
STATIC = Path(__file__).parent / "static"
_cache = {}  # date_str -> (ts, payload)


def fetch_json(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


POOL_SORT = {  # 三个池子认的排序字段不一样，写错会返回空池
    "getTopicZTPool": "lbc:desc",
    "getTopicZBPool": "fbt:asc",
    "getTopicDTPool": "fund:asc",
}


def fetch_pool(kind, date_str):
    """kind: getTopicZTPool 涨停 / getTopicZBPool 炸板 / getTopicDTPool 跌停"""
    url = (f"{BASE}/{kind}?ut={UT}&dpt=wz.ztzt&Pageindex=0&pagesize=500"
           f"&sort={POOL_SORT[kind]}&date={date_str}")
    data = fetch_json(url)
    return (data.get("data") or {}).get("pool") or []


def fmt_time(v):
    if not v:
        return "-"
    s = f"{int(v):06d}"
    return f"{s[0:2]}:{s[2:4]}:{s[4:6]}"


def norm_zt(x):
    return {
        "code": x.get("c"), "name": x.get("n"),
        "price": (x.get("p") or 0) / 1000,
        "pct": round(x.get("zdp") or 0, 2),
        "lbc": x.get("lbc") or 1,                      # 连板数
        "first_seal": fmt_time(x.get("fbt")),          # 首次封板
        "last_seal": fmt_time(x.get("lbt")),           # 最后封板
        "fund": x.get("fund") or 0,                    # 封单资金(元)
        "amount": x.get("amount") or 0,                # 成交额(元)
        "turnover": round(x.get("hs") or 0, 2),        # 换手率%
        "breaks": x.get("zbc") or 0,                   # 炸板次数
        "industry": x.get("hybk") or "-",
    }


def norm_zb(x):
    return {
        "code": x.get("c"), "name": x.get("n"),
        "price": (x.get("p") or 0) / 1000,
        "pct": round(x.get("zdp") or 0, 2),
        "first_seal": fmt_time(x.get("fbt")),
        "breaks": x.get("zbc") or 0,
        "turnover": round(x.get("hs") or 0, 2),
        "industry": x.get("hybk") or "-",
    }


def fetch_indices():
    """三大指数涨跌幅：东方财富 → 新浪 → 腾讯 按序兜底，全失败返回空列表。"""
    try:  # 东方财富 ulist
        url = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2"
               "&secids=1.000001,0.399001,0.399006&fields=f12,f14,f2,f3")
        data = fetch_json(url, timeout=5)
        rows = ((data.get("data") or {}).get("diff")) or []
        if rows:
            return [{"name": r["f14"], "price": r["f2"], "pct": r["f3"]} for r in rows]
    except Exception:
        pass
    try:  # 新浪（需带 Referer）
        url = "https://hq.sinajs.cn/list=sh000001,sz399001,sz399006"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"})
        with urllib.request.urlopen(req, timeout=5) as r:
            text = r.read().decode("gbk", "ignore")
        out = []
        for line in text.strip().split(";"):
            if '="' not in line:
                continue
            f = line.split('="', 1)[1].strip('"').split(",")
            prev, cur = float(f[2]), float(f[3])
            out.append({"name": f[0], "price": cur,
                        "pct": round((cur / prev - 1) * 100, 2) if prev else 0.0})
        if out:
            return out
    except Exception:
        pass
    try:  # 腾讯
        url = "https://qt.gtimg.cn/q=sh000001,sz399001,sz399006"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            text = r.read().decode("gbk", "ignore")
        out = []
        for line in text.strip().split(";"):
            if "~" not in line:
                continue
            f = line.split("~")
            out.append({"name": f[1], "price": float(f[3]),
                        "pct": float(f[32]) if f[32] else 0.0})
        return out
    except Exception:
        return []


def _prev_trading_candidate(date_str, steps_back):
    """从 date_str 往前退 steps_back 个自然日，并跳过周末，返回 YYYYMMDD。"""
    from datetime import date as _date, timedelta
    d = _date(int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8])) - timedelta(days=steps_back)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.strftime("%Y%m%d")


def board_payload(date_str):
    req_date = date_str
    now = time.time()
    hit = _cache.get(date_str)
    if hit and now - hit[0] < 60:
        return hit[1]
    # 东财池子对非交易日会直接返回上一交易日数据却不改日期标签，会把周六标成有数据；
    # 这里主动回退到最近有涨停数据的交易日，并如实标注 requested_date / fallback。
    used = date_str
    zt_raw = []
    for back in range(0, 11):
        cand = _prev_trading_candidate(date_str, back)
        zt_raw = fetch_pool("getTopicZTPool", cand)
        used = cand
        if zt_raw:
            break
    date_str = used
    zt = [norm_zt(x) for x in zt_raw]
    try:
        zb = [norm_zb(x) for x in fetch_pool("getTopicZBPool", date_str)]
    except Exception:
        zb = []
    try:
        dt = fetch_pool("getTopicDTPool", date_str)
        dt_count = len(dt)
    except Exception:
        dt_count = 0
    ladder = {}
    for s in zt:
        ladder.setdefault(s["lbc"], []).append(s)
    industries = {}
    for s in zt:
        industries[s["industry"]] = industries.get(s["industry"], 0) + 1
    ind_top = sorted(industries.items(), key=lambda kv: -kv[1])[:10]
    payload = {
        "date": date_str,
        "requested_date": req_date,
        "fallback": date_str != req_date,
        "indices": fetch_indices(),
        "stats": {
            "zt_count": len(zt), "zb_count": len(zb), "dt_count": dt_count,
            "zb_rate": round(len(zb) / (len(zt) + len(zb)) * 100, 1) if (zt or zb) else 0,
            "max_lbc": max(ladder) if ladder else 0,
        },
        "ladder": {str(k): ladder[k] for k in sorted(ladder, reverse=True)},
        "industries": [{"name": k, "count": v} for k, v in ind_top],
        "zt": sorted(zt, key=lambda s: (-s["lbc"], -s["fund"])),
        "zb": zb,
        "fetched_at": datetime.now().strftime("%H:%M:%S"),
    }
    _cache[req_date] = (now, payload)
    return payload


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/board":
            q = parse_qs(u.query)
            date_str = (q.get("date") or [datetime.now().strftime("%Y%m%d")])[0]
            try:
                payload = board_payload(date_str)
                self._send(200, json.dumps(payload, ensure_ascii=False), "application/json")
            except Exception as e:
                self._send(502, json.dumps({"error": f"数据源暂时不可用: {e}"}, ensure_ascii=False),
                           "application/json")
            return
        path = STATIC / ("index.html" if u.path in ("/", "") else u.path.lstrip("/"))
        if path.is_file() and STATIC in path.parents:
            ctype = "text/html" if path.suffix == ".html" else "application/octet-stream"
            self._send(200, path.read_bytes(), ctype)
            return
        self._send(404, "not found", "text/plain")

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    print(f"涨停板复盘助手已启动: http://{args.host}:{args.port}")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
