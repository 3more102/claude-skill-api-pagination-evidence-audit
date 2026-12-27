# API Pagination Evidence Audit — Claude Code skill

An original offline verification helper for explicit normalized API cursor evidence. Detect repeated cursors, broken chains, items repeated within/across pages, inconsistent declared totals and incomplete captures without contacting an API.

Copy `.claude/skills/api-pagination-evidence-audit` into a project's `.claude/skills/` or personal `~/.claude/skills/`, including scripts/references. Invoke `/api-pagination-evidence-audit examples/clean.json`. See [official Claude Code skills documentation](https://code.claude.com/docs/en/skills).

Run independently with Python 3.9+ from repository root:

```sh
python3 .claude/skills/api-pagination-evidence-audit/scripts/audit.py examples/clean.json
python3 .claude/skills/api-pagination-evidence-audit/scripts/audit.py examples/conflicts.json
python3 -m unittest discover -s tests -v
```

0 complete declared coherent chain with consistent total, 1 findings, 2 invalid input, 3 incomplete/no total review. See [manifest schema](.claude/skills/api-pagination-evidence-audit/references/manifest.md). Caller supplies only normalized opaque labels, item IDs and declared counts, no credentials or HTTP headers. No live requests, no authenticated capture verification or server completeness guarantee. Native Python CLI tests use synthetic fixtures only; live Claude Code activation not tested.
