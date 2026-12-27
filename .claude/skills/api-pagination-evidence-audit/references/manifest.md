# api-pagination-evidence-v1

One UTF-8 JSON object with exactly:

* schema: "api-pagination-evidence-v1".
* capture_context: caller-defined opaque label identifying one comparable capture (same query/filter/sort/snapshot contract). A shared label does not prove actual server consistency.
* start_cursor: null means initial request; a non-null label means intentionally partial capture.
* declared_total: integer 0–1,000,000,000 representing the global expected **unique item count** for the entire capture, or null if not available.
* pages: nonempty ordered array of objects, each exactly capture_context, request_cursor, next_cursor, reported_count, reported_total, item_ids. request_cursor and next_cursor are opaque strings or null; next null is defined as terminal. The actual next-request token is normalized by the caller to the same string as preceding next_cursor. reported_count is declared returned item record count or null; reported_total is global expected unique count or null. item_ids is the complete captured record-ID list for that page (may be empty). Item IDs are stable exact strings; duplicates are findings under this declared uniqueness contract.

Input opaque strings are 1–1000 printable characters and nonblank. Strings are compared exactly (case, leading zeros and spaces are significant). Use nonsecret, stable normalized labels instead of real credentials, URLs or signed cursor tokens. Do not include bodies, authorization headers or other API fields. Normalize API-dependent offset/terminal semantics externally; this helper only understands the explicitly stated cursor contract.

Every request must match the prior next cursor (first request matches start_cursor). A request cursor cannot repeat, including null initial requests. A non-null next cursor already requested is a cycle. Pages after terminal are findings. An empty page that advances to a new cursor is permitted. A final non-null cursor signals incomplete capture and requires review, not automatic failure. A noninitial start prevents a completeness claim. Context mismatch, duplicate IDs and page-count mismatch are findings.

If manifest total exists, every supplied page total must match it. Distinct page totals are findings regardless of manifest total. If manifest total is absent and all supplied page totals agree, that value is used; absent totals are not inferred. Only with a complete, coherent initial-to-terminal chain is unique item count required to equal the total. A coherent partial capture still fails if the distinct observed items exceed its consistent declared global total. With inconsistent contexts/totals, the total gate is unassessed. Missing count declarations are recorded as counts, not invented facts. No consistent total means REVIEW unless another finding causes FAIL. One initial empty terminal page with total 0 can PASS.

Reported findings counts are complete; only the first 100 finding records are emitted. All positions are 1-based. No cursor, item ID or context label is echoed. PASS/0 = complete declared coherent initial-to-terminal chain, no findings, consistent declared total. FAIL/1 = findings. INVALID/2 = malformed or unreadable. REVIEW/3 = incomplete capture/no total with no findings. No guarantee of capture authenticity, correctness, actual server completeness, stable snapshot, access permissions, or external data.

Bounds: 2,000,000 input bytes, 5000 pages, 100,000 total item IDs. Selected local regular file only, no leaf symlink, no adversarial concurrent snapshot guarantee. Duplicate JSON keys and nonfinite constants invalid. No network, live request, credentials or writes.
