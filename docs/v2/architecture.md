# PageTrace 2.0 architecture decisions

Status: proposed, not yet a production deployment.

## Boundaries
- Preserve the 1.x upload and question endpoints until the versioned API has parity.
- The legacy Chroma index is retained unchanged; the current compatibility path is a separate SQLite vector index with explicit rebuild.
- The first quality slice uses offline BM25 and binary relevance metrics. It is an experimental baseline, not a new production retriever.
- Establish immutable document versions and passage IDs before exposing source-level access controls.
- Evaluate answerability separately from retrieval metrics; a query without a relevant source must not be scored as an ordinary answerable query.
- Store source locations and extracted text independently of model output; the model cannot authorize access or manufacture evidence identifiers.

## Delivery sequence
1. Establish reproducible quality baselines, interface conventions, and CI.
2. Add versioned ingestion and persistent document registry with explicit migration.
3. Implement hybrid retrieval and measure against the offline baseline.
4. Add claim-level evidence, source viewer, and comparison workflows.
5. Add observability, security validation, and release acceptance checks.

## Data handling
The current backend sends extracted text to configured OpenAI services and is intended for trusted local use. Version 2 must enforce workspace isolation before public or multi-tenant deployment. Do not include real customer documents, credentials, or private traces in fixtures. No production metrics should be implied by sample data.
