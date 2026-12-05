"""Generate docs/API_SPEC.md from docs/openapi.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parents[2]
OPENAPI_PATH = ROOT_DIR / "docs" / "openapi.yaml"
API_SPEC_PATH = ROOT_DIR / "docs" / "API_SPEC.md"


def _schema_name(schema: dict[str, Any] | None) -> str:
    if not schema:
        return "—"
    if "$ref" in schema:
        return schema["$ref"].split("/")[-1]
    return schema.get("type", "object")


def generate_markdown(spec: dict[str, Any]) -> str:
    """Render a Markdown API reference from a parsed OpenAPI dict."""
    info = spec.get("info", {})
    lines: list[str] = [
        f"# {info.get('title', 'API Specification')} (v{info.get('version', '0.1.0')})",
        "",
        f"> Generated automatically from `docs/openapi.yaml` by `backend/scripts/gen_api_docs.py`. Do not edit manually.",
        "",
    ]
    if info.get("description"):
        lines.extend([info["description"].strip(), ""])

    servers = spec.get("servers", [])
    if servers:
        lines.append("## Base URLs")
        for srv in servers:
            lines.append(f"- `{srv.get('url', '')}` — {srv.get('description', '')}")
        lines.append("")

    lines.append("## Endpoints")
    lines.append("")
    paths = spec.get("paths", {})
    for path, methods in paths.items():
        for method, op in methods.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            summary = op.get("summary", "")
            op_id = op.get("operationId", "")
            tags = ", ".join(op.get("tags", [])) or "General"
            auth = "Required" if op.get("security") else "Public / Optional"
            lines.append(f"### `{method.upper()} {path}`")
            if summary:
                lines.append(f"- **Summary:** {summary}")
            lines.append(f"- **Tag:** {tags} | **Operation ID:** `{op_id}` | **Auth:** {auth}")

            params = op.get("parameters", [])
            if params:
                lines.append("- **Parameters:**")
                for p in params:
                    lines.append(
                        f"  - `{p.get('name')}` ({p.get('in')}, required={p.get('required', False)})"
                    )

            req_body = op.get("requestBody", {})
            if req_body:
                content = req_body.get("content", {})
                json_schema = content.get("application/json", {}).get("schema")
                lines.append(f"- **Request Body:** `{_schema_name(json_schema)}`")

            responses = op.get("responses", {})
            if responses:
                lines.append("- **Responses:**")
                for status, resp in responses.items():
                    content = resp.get("content", {})
                    json_schema = content.get("application/json", {}).get("schema")
                    lines.append(
                        f"  - `{status}`: {resp.get('description', '')} (`{_schema_name(json_schema)}`)"
                    )
            lines.append("")

    schemas = spec.get("components", {}).get("schemas", {})
    if schemas:
        lines.append("## Schemas")
        lines.append("")
        for name, schema in schemas.items():
            lines.append(f"### `{name}`")
            props = schema.get("properties", {})
            required = set(schema.get("required", []))
            if props:
                lines.append("| Field | Type | Required | Notes |")
                lines.append("|---|---|---|---|")
                for prop_name, prop_def in props.items():
                    ptype = _schema_name(prop_def)
                    if prop_def.get("nullable"):
                        ptype += " (nullable)"
                    req_flag = "Yes" if prop_name in required else "No"
                    ex = f"e.g. `{prop_def['example']}`" if "example" in prop_def else ""
                    lines.append(f"| `{prop_name}` | `{ptype}` | {req_flag} | {ex} |")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    spec = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
    md = generate_markdown(spec)
    API_SPEC_PATH.write_text(md, encoding="utf-8")
    print(f"Generated {API_SPEC_PATH}")


if __name__ == "__main__":
    main()
