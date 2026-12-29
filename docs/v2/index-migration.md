# SQLite search index and local access

The 29 December release-readiness work removes the ChromaDB/LangChain runtime (and its orjson dependency). The replacement performs exact cosine retrieval over normalized float32 vectors stored in SQLite, scored in bounded NumPy batches. It uses the official OpenAI SDK for embeddings and chat. Model identity and vector dimension are validated. Replacement commits new passages and removal of obsolete passages in one SQLite transaction; provider failure leaves the prior revision searchable.

## Existing installations

1. Stop PageTrace. Back up the complete app/data directory, including the registry, PDFs and legacy vector store.
2. Install the revised requirements in a fresh virtual environment. Configure OPENAI_API_KEY using the ignored .env. The default embedding model is text-embedding-3-small.
3. Confirm the registered PDFs are allowed to be sent to OpenAI for embedding (this may incur API charges).
4. Run `python scripts/rebuild_vector_index.py --confirm-openai-processing` from the repository root. It verifies each current registered PDF's SHA-256 before re-indexing; it publishes the new index only after every current registered original succeeds. It refuses to overwrite an existing new index. The old Chroma files and revision catalogue remain untouched.
5. Start the backend and inspect retrieval and citations. Original historical PDFs remain accessible through the registry. Legacy passages not backed by the registry require explicit re-upload of original documents; they are not silently imported.

To recover from a rebuild error, inspect the cause and repeat only after fixing it; never delete legacy data or remove the backup to force startup. To change embedding models, use a separately backed-up index and rebuild deliberately.

## Local access

Set a private random PAGETRACE_ACCESS_TOKEN of at least 32 bytes in your ignored local .env. Use the same hostname for the UI and API (localhost or 127.0.0.1); set NEXT_PUBLIC_API_URL if necessary. Restart the backend and sign in using that token. The server creates an eight-hour signed HttpOnly, SameSite=Strict cookie; the token is not stored in the browser. A CLI may use Authorization: Bearer with the token. Sign out removes the browser cookie; rotating the configured token invalidates all existing cookies. Protected conversations are kept in memory. Earlier public-mode local-storage history is not deleted automatically.

The gate is optional to preserve local workflows. The service remains loopback-only; users with the token share the same local documents. It is **not** a multi-user/tenant authorization solution. Rate limits per local instance are 12 chats/minute per chat endpoint, 6 uploads/minute and 5 sign-in attempts/minute. They reset on restart; production needs distributed rate limits, HTTPS, tenant isolation and revocable sessions.

Exact retrieval has linear scan cost; the small synthetic benchmark is not a realistic production capacity guarantee. Compare retrieval quality and latency with real embeddings before release.
