# tailfeed-network MCP

MCP server exposing the TailFeed network to AI agents: live onchain price-feed reads (Robinhood Chain testnet 46630) plus the network's machine-readable agent-program manifests.

Zero dependencies (pure stdlib incl. bundled pure-python keccak). Speaks stdio JSON-RPC 2.0 (MCP protocol, `initialize` / `tools` / `resources`).

## Quick start

```bash
python3 server.py
```

MCP client config (Claude Desktop / any MCP launcher):

```json
{
  "mcpServers": {
    "tailfeed-network": {
      "command": "python3",
      "args": ["/path/to/server.py"]
    }
  }
}
```

## Tools

| tool | what it does |
|------|--------------|
| `list_feeds` | every live TailFeed feed: stock symbol, AggregatorV3 proxy address, decimals, metadata (source: feeds.json) |
| `read_feed` | live onchain `latestRoundData()` for a stock symbol — price, roundId, updatedAt, straight from the feed contract |
| `get_agent_programs` | current network agent programs (holding rebate, operator bonds, welcome allocations) from the rewards hub manifest |

## Resources

- `feeds://manifest` — raw feed registry manifest (registry address, proxies, RPC)
- `rewards://overview` — network overview + agent-programs hub pointer

## Notes

- Feed reads are free, keyless, forever. Each feed is an independent verified AggregatorV3 contract on Robinhood Chain testnet (chainId 46630).
- The agent-programs hub lives at https://rewards.tailfeed.dev — manifests there include onchain verification steps so an agent can validate every term itself before transacting.
- Onchain endpoints: 5-minute deviation/heartbeat batch publishing; a public watchdog audits all feeds hourly during US market hours.


> Registered in the official MCP Registry as `dev.tailfeed.network/mcp` ([entry](https://registry.modelcontextprotocol.io/v0/servers/dev.tailfeed.network/mcp/latest)) · Downloadable bundle: [tailfeed-mcp-1.0.0.mcpb](https://github.com/slugelife-ux/tailfeed-mcp/releases/download/v1.0.0/tailfeed-mcp-1.0.0.mcpb)
