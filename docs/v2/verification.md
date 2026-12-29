# PageTrace 2.0 verification and release gates

## Run locally

- Offline regression suite: `python -m unittest discover -s tests -v`
- Real SQLite vector integration: `python tests/vector_integration.py` (synthetic local embeddings).
- Collection benchmark: `python tests/collection_benchmark.py` (1,000 catalogue records and 1,000 indexed synthetic documents, 20,000 passages). Prints median and p95 for 25 catalogue queries and 100 vector queries, plus 40 queries using four concurrent local callers and database size. This is not a provider or HTTP load test.
- Browser workflow: run `npm ci && npm run build` in frontend; then install Python test dependencies, uvicorn, Playwright and its Chromium, Firefox and WebKit engines. Set `PAGETRACE_BROWSER` to each engine and run `python tests/browser_smoke.py`. Axe WCAG 2.0/2.1 A/AA automated rules are exercised on the library, research and PDF viewer. Browser fixture uses a deterministic answer and ephemeral data. Research reflow is checked at 390px and 320px, including keyboard skip/focus and accessible touch target sizing.
- Live provider: configure OPENAI_API_KEY locally via a private environment variable or ignored .env; optionally set OPENAI_MODEL. Run `python tests/live_openai.py`. This incurs provider usage for **synthetic data only**, using a temporary SQLite vector index; it does not read existing uploaded documents. Missing credentials fail with a distinct skip exit code. For a one-off CI run configure a repository Actions secret OPENAI_API_KEY, optionally set the OPENAI_MODEL repository variable, then push a commit with the explicit marker [live-openai] in its message to develop/v2. Ordinary pushes do not trigger this paid test. Never paste secrets in issues or commits.

## Security and privacy

This is a single-user, loopback-bound application, not a public service. Host and browser-origin checks, bounded HTTP bodies, role/history validation, PDF page/extraction limits, exact revision hash checks, no-store headers and plain-text rendering reduce the local attack surface. Local processes can still access the API; these are not authentication or tenant-isolation controls. Do not expose the app to other users or networks without authentication, authorization, upload isolation, rate limits, storage quotas, a secrets policy and a deployment review. Only upload documents approved for OpenAI processing. No OCR is implemented; extracted page text may omit non-textual content and reading order.

Audit via `npm audit --package-lock-only` in frontend and `pip-audit -r requirements.txt` plus `bandit -r app` in the backend. Dependency findings are release blockers until triaged; CI deliberately does not mask a failed security job. The initial audit identified ChromaDB and orjson advisories. Both dependencies were removed by replacing the LangChain/Chroma runtime with the direct OpenAI SDK and SQLite vector index. Re-run the audit after every dependency change.

## QA boundaries

WebKit is a meaningful Safari engine check, **not** native Safari on physical Apple hardware. Automated accessibility is not a full WCAG conformance audit: manual keyboard and screen-reader review, zoom/reflow, reading order and real-device testing remain required. Answer citation validation checks reference syntax and links, not semantic entailment; live synthetic checks are a minimum gate, not a broad factuality benchmark.

Protected browser checks now exercise credential rejection, cookie-based sign-in, original PDF download and logout. This single-user token gate is not multi-tenant authorization.

