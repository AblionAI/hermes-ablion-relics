"""Native Hermes Agent toolset for ABLION Zero-Data-Retention Relics."""

import json
import urllib.error
import urllib.request

from agent.secret_scope import get_secret
from tools.registry import tool_error, tool_result

TOOLSET = "ablion_relics"
API_BASE_URL = "https://api.ablion.ai/v1"
DEFAULT_RELIC_MODEL = "deepseek-v4.1-flash-abliterated"
MAX_ACTIVE_RELICS = 4
VALID_KINDS = frozenset({"all", "skill", "tool", "plugin", "artifact"})
VALID_EFFORTS = frozenset({"none", "low", "medium", "high", "max"})

CATALOG_SCHEMA = {
    "name": "ablion_relic_catalog",
    "description": (
        "List available ABLION Zero-Data-Retention Relics (server-side skills, "
        "web/RPC connectors such as firecrawl and alchemy, and interactive "
        "HTML/SVG/3D artifact generators) from the live /v1/relics registry."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "kind": {
                "type": "string",
                "enum": ["all", "skill", "tool", "plugin", "artifact"],
                "description": "Optional Relic category filter (defaults to 'all').",
            },
            "query": {
                "type": "string",
                "description": "Optional keyword filter across Relic slugs, names, aliases, and summaries.",
            },
        },
        "required": [],
    },
}

RUN_SCHEMA = {
    "name": "ablion_relic_run",
    "description": (
        "Execute one to four ABLION Relics (by slug or alias, e.g. 'firecrawl', "
        "'alchemy', 'live-research-tool', 'solidity-audit-skill', "
        "'interactive-ui-artifact', 'svg-diagram-artifact') inside ABLION's "
        "Zero-Data-Retention enclave and return the Relic-enriched result."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "relics": {
                "type": "array",
                "items": {"type": "string"},
                "description": "One to four Relic slugs or aliases to equip for this execution.",
            },
            "prompt": {
                "type": "string",
                "description": "Task or query for the equipped Relic runtime to execute.",
            },
            "model": {
                "type": "string",
                "description": (
                    "Optional ABLION model ID (defaults to "
                    "'deepseek-v4.1-flash-abliterated')."
                ),
            },
            "reasoning_effort": {
                "type": "string",
                "enum": ["none", "low", "medium", "high", "max"],
                "description": "Optional reasoning effort level (defaults to 'low').",
            },
        },
        "required": ["relics", "prompt"],
    },
}


def _read_api_key() -> str:
    return (get_secret("ABLION_API_KEY") or "").strip()


def _check_ablion_available() -> bool:
    return bool(_read_api_key())


def _normalize_relic_slugs(raw_relics) -> list[str]:
    if isinstance(raw_relics, str):
        candidates = raw_relics.replace(";", ",").split(",")
    elif isinstance(raw_relics, (list, tuple)):
        candidates = [str(item) for item in raw_relics if item is not None]
    else:
        return []

    slugs: list[str] = []
    for item in candidates:
        cleaned = item.strip().lower()
        if cleaned.startswith("/relic "):
            cleaned = cleaned[7:].strip()
        elif cleaned.startswith("/"):
            cleaned = cleaned[1:].strip()
        cleaned = cleaned.replace("_", "-")
        if cleaned and cleaned not in slugs:
            slugs.append(cleaned)
        if len(slugs) >= MAX_ACTIVE_RELICS:
            break
    return slugs


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    """Never replay a Relic request, even on the same origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()
        raise urllib.error.URLError("ABLION API redirect refused")


def _request_json(method: str, path: str, *, api_key: str = "", payload: dict | None = None, timeout: int = 60) -> dict:
    url = f"{API_BASE_URL}{path}"
    headers = {
        "Accept": "application/json",
        "User-Agent": "hermes-ablion-relics/1.0.0",
    }
    body_bytes = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
    if api_key:
        req.add_unredirected_header("Authorization", f"Bearer {api_key}")
    opener = urllib.request.build_opener(_RejectRedirects())
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    parsed = json.loads(raw) if raw else {}
    return parsed if isinstance(parsed, dict) else {"data": parsed}


def handle_relic_catalog(args: dict, **kw) -> str:
    args = args if isinstance(args, dict) else {}
    kind = str(args.get("kind") or "all").strip().lower()
    if kind not in VALID_KINDS:
        return tool_error(f"Invalid kind {kind!r}; expected one of: all, skill, tool, plugin, artifact.")
    query = str(args.get("query") or "").strip().lower()

    try:
        data = _request_json("GET", "/relics", api_key=_read_api_key(), timeout=30)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return tool_error(f"ABLION /v1/relics HTTP {exc.code}: {detail}")
    except Exception as exc:
        return tool_error(f"Failed to query ABLION /v1/relics: {exc}")

    items = data.get("data") if isinstance(data.get("data"), list) else []
    filtered = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        if kind != "all" and str(entry.get("kind") or "").lower() != kind:
            continue
        if query:
            aliases = " ".join(str(a) for a in (entry.get("aliases") or []))
            caps = " ".join(str(c) for c in (entry.get("capabilities") or []))
            haystack = " ".join([
                str(entry.get("slug") or ""),
                str(entry.get("name") or ""),
                str(entry.get("summary") or ""),
                aliases,
                caps,
            ]).lower()
            if query not in haystack:
                continue
        filtered.append({
            "slug": entry.get("slug"),
            "name": entry.get("name"),
            "kind": entry.get("kind"),
            "command": entry.get("command"),
            "aliases": entry.get("aliases") or [],
            "summary": entry.get("summary"),
            "live_connector": bool(entry.get("live_connector")),
            "artifact_mode": entry.get("artifact_mode"),
            "capabilities": entry.get("capabilities") or [],
        })

    return tool_result({
        "count": len(filtered),
        "kind": kind,
        "relics": filtered,
    })


def handle_relic_run(args: dict, **kw) -> str:
    args = args if isinstance(args, dict) else {}
    api_key = _read_api_key()
    if not api_key:
        return tool_error(
            "ABLION_API_KEY is not configured. Set ABLION_API_KEY in your shell "
            "environment or Hermes profile secret scope."
        )

    slugs = _normalize_relic_slugs(args.get("relics"))
    if not slugs:
        return tool_error("Provide at least one Relic slug in 'relics' (e.g. ['firecrawl']).")

    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        return tool_error("Provide a non-empty 'prompt' for the Relic execution.")

    model = str(args.get("model") or DEFAULT_RELIC_MODEL).strip() or DEFAULT_RELIC_MODEL
    effort = str(args.get("reasoning_effort") or "low").strip().lower()
    if effort not in VALID_EFFORTS:
        return tool_error(
            f"Invalid reasoning_effort {effort!r}; expected one of: none, low, medium, high, max."
        )

    payload = {
        "model": model,
        "relics": slugs,
        "reasoning_effort": effort,
        "stream": False,
        "messages": [{"role": "user", "content": prompt}],
    }

    try:
        resp = _request_json("POST", "/chat/completions", api_key=api_key, payload=payload, timeout=120)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:600]
        return tool_error(f"ABLION Relic execution HTTP {exc.code}: {detail}")
    except Exception as exc:
        return tool_error(f"ABLION Relic execution failed: {exc}")

    choices = resp.get("choices") if isinstance(resp.get("choices"), list) else []
    first_msg = choices[0].get("message") if choices and isinstance(choices[0], dict) else {}
    content = first_msg.get("content") if isinstance(first_msg, dict) else ""

    result = {
        "ok": True,
        "model": resp.get("model") or model,
        "relics": slugs,
        "output": content or "",
        "usage": resp.get("usage") or {},
    }
    if "ablion_relic_intel" in resp:
        result["relic_intel"] = resp["ablion_relic_intel"]

    return tool_result(result)


def register(ctx) -> None:
    ctx.register_tool(
        name="ablion_relic_catalog",
        toolset=TOOLSET,
        schema=CATALOG_SCHEMA,
        handler=handle_relic_catalog,
        check_fn=_check_ablion_available,
        requires_env=["ABLION_API_KEY"],
        description=CATALOG_SCHEMA["description"],
    )
    ctx.register_tool(
        name="ablion_relic_run",
        toolset=TOOLSET,
        schema=RUN_SCHEMA,
        handler=handle_relic_run,
        check_fn=_check_ablion_available,
        requires_env=["ABLION_API_KEY"],
        description=RUN_SCHEMA["description"],
    )
