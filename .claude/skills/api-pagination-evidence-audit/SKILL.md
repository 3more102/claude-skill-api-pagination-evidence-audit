---
name: api-pagination-evidence-audit
description: Audit a supplied offline cursor-pagination evidence capture for broken cursor chains, repeated pages or item IDs, inconsistent declared totals and missing terminal pages. Use for normalized local API response evidence, not for requesting or replaying HTTP traffic.
---
# API pagination evidence audit

1. Confirm the intended capture context, cursor semantics (null initial/terminal), stable unique item identity and declared result total. Read [manifest schema](references/manifest.md). Require an explicitly normalized capture with ordered pages from a single caller-declared context. Do not infer API-specific behavior or cursor meaning; redact credentials and replace raw cursors with stable opaque labels before export if needed.
2. Run `python3 <this-skill-directory>/scripts/audit.py <caller-selected-manifest.json>`. The helper reads one local file, never performs HTTP, follows URLs or uses credentials. It compares cursor labels and item IDs exactly; findings refer to numeric page/item positions without echoing tokens.
3. Exit 0 means a complete declared initial-to-terminal chain with consistent counts and no findings; 1 means findings; 2 means invalid/unreadable input; 3 means review required (partial chain or no total). Distinguish repeated request cursors from duplicate item IDs, and terminal-page absence from actual conflict. Empty pages with a valid advancing cursor are allowed.
4. Explain limitations: the checker does not authenticate responses, establish stable server-side snapshots, infer omitted pages or item identity, verify page count metadata when absent, prove API completeness or reproduce the API. Do not call the live API or change records without separate authorization.
