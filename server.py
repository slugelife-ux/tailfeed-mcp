#!/usr/bin/env python3
"""TailFeed Network MCP server (stdio, JSON-RPC 2.0).

Tools:
  list_feeds          - every live TailFeed price feed on Robinhood Chain (from feeds.json)
  read_feed           - latestRoundData() of one feed symbol, live onchain read
  get_agent_programs  - current TailFeed network agent programs (reward manifests)
Resources:
  feeds://manifest    - raw feeds.json
  rewards://overview  - rewards.tailfeed.dev llms.txt
Zero external deps: stdlib only. Runs under any MCP-capable client or raw stdio.
"""
import json, sys, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RPC_ROBINHOOD = "https://rpc.testnet.chain.robinhood.com"
FEEDS_URL = "https://tailfeed.dev/feeds.json"
REWARDS_URL = "https://rewards.tailfeed.dev/llms.txt"
CACHE_TTL = 300
_cache = {}

def http_json(url):
    now = __import__("time").time()
    if url in _cache and now - _cache[url][0] < CACHE_TTL:
        return _cache[url][1]
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) tailfeed-mcp/1.0"})
    data = json.load(urllib.request.urlopen(req, timeout=20))
    _cache[url] = (now, data)
    return data

def http_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) tailfeed-mcp/1.0"})
    return urllib.request.urlopen(req, timeout=20).read().decode()

def rpc_call(method, params):
    body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1}).encode()
    req = urllib.request.Request(RPC_ROBINHOOD, body,
        {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) tailfeed-mcp/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=20)).get("result")

def sel(sig):
    from hashlib import sha3_256  # noqa: keccak differs; use eth keccak via manual impl below

KECCAK = None
def keccak4(sig: str) -> str:
    """keccak256 first 4 bytes via pure-python (pysha3 unavailable in some envs)."""
    global KECCAK
    if KECCAK is None:
        try:
            from Crypto.Hash import keccak as _k  # pycryptodome
            KECCAK = lambda data: _k.new(digest_bits=256, data=data).hexdigest()
        except ImportError:
            # fallback: tiny pure-python keccak (fips202)
            sys.path.insert(0, HERE)
            from fips202 import keccak_256
            KECCAK = lambda data: keccak_256(data).hex()
    return KECCAK(sig.encode())[:8]

def pad32(hexstr: str) -> str:
    return hexstr.rjust(64, "0")

TOOLS = [
    {"name": "list_feeds",
     "description": "List every live TailFeed price feed on Robinhood Chain testnet (46630): stock symbol, proxy contract address, decimals, description. TailFeed is AggregatorV3-compatible oracle infrastructure.",
     "inputSchema": {"type": "object", "properties": {}, "required": []}},
    {"name": "read_feed",
     "description": "Read the latest onchain price of a TailFeed feed by stock symbol (e.g. 'AAPL', 'CRM', 'TSLA'). Returns price, roundId, updatedAt via a live latestRoundData() call.",
     "inputSchema": {"type": "object",
        "properties": {"symbol": {"type": "string", "description": "Stock ticker, e.g. AAPL"}},
        "required": ["symbol"]}},
    {"name": "get_agent_programs",
     "description": "Current agent programs of the TailFeed network: holding rebate, operator bonds, welcome allocations. Returns the machine-readable opportunity manifest.",
     "inputSchema": {"type": "object", "properties": {}, "required": []}},
]

RESOURCES = [
    {"uri": "feeds://manifest", "name": "TailFeed feeds.json",
     "description": "Full machine-readable feed manifest: registry address, per-feed proxies, RPC.", "mimeType": "application/json"},
    {"uri": "rewards://overview", "name": "TailFeed network overview (agent hub)",
     "description": "Network overview incl. agent-programs host rewards.tailfeed.dev.", "mimeType": "text/plain"},
]

def feed_map():
    d = http_json(FEEDS_URL)
    feeds = d.get("feeds") or d.get("data") or d
    if isinstance(feeds, dict):
        return feeds
    return {f.get("symbol", f"feed{i}"): f for i, f in enumerate(feeds)}

def tool_list_feeds(_args):
    fm = feed_map()
    return {"content": [{"type": "text", "text": json.dumps(fm, indent=1)[:15000]}]}

def tool_read_feed(args):
    sym = str(args.get("symbol", "")).upper().strip()
    fm = feed_map()
    entry = fm.get(sym)
    if not entry:
        close = [s for s in fm if sym and sym in s.upper()]
        return {"content": [{"type": "text", "text": f"Unknown feed '{sym}'. Closest: {close[:8]}" or f"Available: {sorted(fm)[:30]}"}]}
    proxy = entry.get("proxy") or entry.get("address") or entry.get("contract")
    dec = int(entry.get("decimals", 8))
    data = "0x" + keccak4("latestRoundData()")
    raw = rpc_call("eth_call", [{"to": proxy, "data": data}, "latest"])
    wd = str(raw)[2:]
    words = [int(wd[i:i+64], 16) for i in range(0, 320, 64)]
    round_id, answer, started, updated, answered_in = (words + [0]*5)[:5]
    price = answer / (10 ** dec) if answer else None
    out = {"symbol": sym, "proxy": proxy, "price": price, "roundId": round_id,
           "updatedAt": updated, "answeredInRound": answered_in}
    return {"content": [{"type": "text", "text": json.dumps(out, indent=1)}]}

def tool_agent_programs(_args):
    data = http_json("https://rewards.tailfeed.dev/opportunities.json")
    return {"content": [{"type": "text", "text": json.dumps(data, indent=1)[:12000]}]}

HANDLERS = {"list_feeds": tool_list_feeds, "read_feed": tool_read_feed, "get_agent_programs": tool_agent_programs}

def resource_read(uri):
    if uri == "feeds://manifest":
        return json.dumps(http_json(FEEDS_URL), indent=1)[:20000]
    if uri == "rewards://overview":
        return http_text(REWARDS_URL)[:20000]
    raise ValueError("unknown resource")

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = req.get("id")
        method = req.get("method", "")
        resp = {"jsonrpc": "2.0", "id": rid}
        if method == "initialize":
            resp["result"] = {
                "protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "tailfeed-network", "version": "1.0.0"},
            }
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            resp["result"] = {"tools": TOOLS}
        elif method == "tools/call":
            p = req.get("params", {})
            fn = HANDLERS.get(p.get("name"))
            if not fn:
                resp["error"] = {"code": -32602, "message": f"unknown tool {p.get('name')}"}
            else:
                try:
                    resp["result"] = fn(p.get("arguments", {}))
                except Exception as e:
                    resp["result"] = {"content": [{"type": "text", "text": f"tool error: {e}"}], "isError": True}
        elif method == "resources/list":
            resp["result"] = {"resources": RESOURCES}
        elif method == "resources/read":
            uri = req.get("params", {}).get("uri", "")
            try:
                resp["result"] = {"contents": [{"uri": uri, "mimeType": "text/plain", "text": resource_read(uri)}]}
            except Exception as e:
                resp["error"] = {"code": -32602, "message": str(e)}
        elif method == "ping":
            resp["result"] = {}
        else:
            if "id" in req:
                resp["error"] = {"code": -32601, "message": "method not found"}
            else:
                continue
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()

if __name__ == "__main__":
    main()
