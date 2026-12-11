# ABLION Relics plugin for Hermes Agent

Discover and execute [ABLION](https://www.ablion.ai/developers#hermes)
Zero-Data-Retention **Relics** — server-side skills, live web and multi-chain
RPC connectors, and self-contained HTML/SVG/3D artifact generators — as native
tools inside [Hermes Agent](https://github.com/NousResearch/hermes-agent)
(`>=1.0.0`).

Works alongside [`AblionAI/hermes-ablion`](https://github.com/AblionAI/hermes-ablion)
or with any other active model provider configured in Hermes Agent.

## Setup

Create an [ABLION account](https://www.ablion.ai/api-keys) and mint an
`ABLION_API_KEY` in the developer dashboard.

Install from this repository:

```sh
hermes plugins install https://github.com/AblionAI/hermes-ablion-relics
```

Once listed in the Hermes Plugin Catalog, installation by catalog name is also
available:

```sh
hermes plugins install ablion-relics
```

Configure `ABLION_API_KEY` in your shell environment or Hermes's profile-managed
secret scope. When `ABLION_API_KEY` is present, Hermes enables the
`ablion_relics` toolset automatically.

## Provided tools

| Tool | Purpose |
| :--- | :--- |
| `ablion_relic_catalog` | Queries `https://api.ablion.ai/v1/relics` to list available Relics, with optional `kind` (`all`, `skill`, `tool`, `plugin`, `artifact`) and `query` filtering. |
| `ablion_relic_run` | Executes 1–4 Relics (`relics: ["firecrawl"]`, `prompt`, optional `model` and `reasoning_effort`) inside ABLION's Zero-Data-Retention enclave via `/v1/chat/completions`. |

### Built-in Relic examples

- `firecrawl` — Live URL-to-Markdown scraping and anonymized web search
- `alchemy` — Read-only EVM and Solana JSON-RPC balances, receipts, logs, and contract reads
- `live-research-tool` — Anonymized multi-source live web verification with primary citations
- `solidity-audit-skill` — Smart-contract vulnerability triage, PoC harnesses, and patch diffs
- `interactive-ui-artifact` — Self-contained single-file HTML/CSS/JS interactive apps
- `svg-diagram-artifact` — Self-contained architectural SVG diagrams
- `threejs-spatial-artifact` — Interactive 60fps Three.js spatial 3D scenes

New Relics added to ABLION's `/v1/relics` registry become immediately
discoverable through `ablion_relic_catalog` without reinstalling the plugin.

## Network and credential disclosure

When `ablion_relic_catalog` or `ablion_relic_run` is invoked, this plugin
connects to `api.ablion.ai` over HTTPS using `ABLION_API_KEY` read via Hermes's
`agent.secret_scope.get_secret` API. `ablion_relic_run` transmits the tool's
`prompt`, selected `relics` slugs, `model`, and `reasoning_effort` to
`api.ablion.ai/v1/chat/completions`, consuming your ABLION free daily allowance
or prepaid credit balance. Live-connector Relics perform external web or RPC
reads server-side inside ABLION's enclave without exposing your client IP.
ABLION enforces Zero-Data-Retention at the gateway (no prompt or completion
storage, client IP stripped); if `openai/gpt-6-luna` is explicitly requested as
`model`, upstream OpenAI API may retain de-identified data under OpenAI's
platform policy.

This plugin uses only Python's standard library alongside Hermes's public
`agent.secret_scope` and `tools.registry` APIs. It declares zero external Python
dependencies, reads no local credential files directly, runs no shell commands,
starts no background services, collects no telemetry, and never self-updates.

## Development and validation

From a prepared Hermes Agent checkout:

```sh
HERMES_PYTHON="$PWD/.venv/bin/python" scripts/run_tests.sh /absolute/path/to/hermes-ablion-relics/tests/test_relic_tools.py --import-mode=importlib -q
HERMES_HOME=/absolute/path/to/disposable-hermes-home .venv/bin/python hermes plugins validate /absolute/path/to/hermes-ablion-relics --install-deps
```
