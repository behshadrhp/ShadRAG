# RAG (Retrieval-Augmented Generation)

ShadRAG uses Retrieval-Augmented Generation to ground policy/product answers in company documents instead of relying on the language model's memory. The implementation is intentionally small and lives in `support/rag.py`, with the model-facing tool wrapper in `support/tools.py:rag_knowledge` and tool dispatch in `support/agents.py`.

## Why RAG Is Used

- The fictional air conditioning company has policy/product knowledge in `docs/policy/*.pdf` (refund rules, product FAQ, and a file intended as warranty policy).
- The local Ollama model (`gemma4:e2b`) is instructed not to invent policy conditions, warranty coverage, or product details and to answer documentation questions using retrieved ShadRAG context.
- RAG provides relevant PDF text chunks to the agent as a tool result (`search_knowledge_base`) during the conversation, separate from SQLite customer/order data.

## Knowledge Base Structure

`support/rag.py:load_documents()` reads every file in `docs/policy/` whose name ends with `.pdf`. In the repository, `docs/policy/` contains exactly three PDFs:

| File | Pages | Extracted content summary (verified with `pdftotext` and source inspection) |
|---|---|---|
| `docs/policy/product_faq.pdf` | 4 | "ShadRAG — Knowledge Base", Product Documentation & Customer Support Knowledge Base, category HVAC / Air Conditioning. Sections: (1) Energy efficiency/temperature settings: recommended 24–26°C; (2) Maintenance: professional service every 3 months, filter cleaning every 2 weeks with 6-step procedure including "Never reinstall a wet filter"; (3) Installation & warranty: professional installation strongly recommended, self-installation voids product warranty; (4) Electrical requirements/stabilizers: minimum 4 KVA for 1.5 Ton, 5 KVA for 2 Ton; (5) Specifications/cooling capacity: 1, 1.5, and 2 Ton models, suitable room size approximately 100–250 sq ft; (6) Quick Reference table; copyright/disclaimer stating fictional company FAQ. |
| `docs/policy/refund_policy.pdf` | 4 | "Refund Policy — Knowledge Base", Customer Support Policy. Sections: (1) Refund Eligibility — standard requests within 30 days of delivery; unused products full refund in original packaging; damaged/defective eligible for consideration within 90 days subject to review/verification; installation charges non-refundable; (2) Refund Request Process — contact support, provide original Order ID, explain refund reason, wait for review/confirmation; required info: Order ID, refund reason, customer contact; (3) Processing & Payment — 7–10 business days typically for approved requests, refunded to original payment method; (4) Exceptions & Restrictions — promotional/sale purchases exchange only, custom/special-order products non-refundable, customer-caused damage may cause denial subject to inspection/review; (5) Quick Reference table; (6) Customer Support Guidelines (7 rules including never guarantee approval before review) and disclaimer stating fictional company demonstration policy. |
| `docs/policy/warranty_policy.pdf` | 5 | **Content anomaly**: extracted text is titled "Refund Policy — Knowledge Base" and contains the refund policy sections/guidelines (same 559 words after whitespace extraction; formatting/line spacing differs from `refund_policy.pdf`). Searches of the extracted text for "warrant", "compressor", "PCB", and "refrigerant" find no warranty coverage terms. The filename suggests warranty content and the support prompt expects warranty policy information, but this file currently duplicates refund policy text. |

The PDFs were inspected read-only. `docs/policy/` was not modified by this documentation task.

## Ingestion Pipeline

Ingestion is a manual function call, not part of web startup or request handling. `support/rag.py` code:

```python
client = chromadb.PersistentClient(path="./chromadb")

embedding_fn = DefaultEmbeddingFunction()

collection = client.get_or_create_collection(
    name="shadrag",
    embedding_function=embedding_fn,
)
```

Then:

```python
def load_documents():
    docs_path = "docs/policy/"

    documents = []
    ids = []

    for filename in os.listdir(docs_path):
        if filename.endswith(".pdf"):
            filepath = os.path.join(docs_path, filename)
            reader = PdfReader(filepath)

            raw_text = ""
            for page in reader.pages:
                raw_text += page.extract_text()

            chunks = chunk_text(raw_text, size=1000)

            for i, chunk in enumerate(chunks):
                documents.append(chunk)
                ids.append(f"{filename}_{i}")

    if documents:
        collection.add(documents=documents, ids=ids)

    print(f"Loaded {len(documents)} chunks into ChromaDB")
```

Pipeline stages:

1. **Directory scan**: `os.listdir("docs/policy/")` preserves filesystem order (not sorted in code); filters `.pdf` suffix. Relative path requires running from the repository root.
2. **PDF processing/text extraction**: creates `pypdf.PdfReader(filepath)` for each PDF and concatenates `page.extract_text()` for every page into one `raw_text` string with no explicit page separator or newline insertion.
3. **Chunking**: calls `chunk_text(raw_text, size=1000)` per PDF:
   ```python
   def chunk_text(text, size=1000):
       words = text.split()
       chunks = []
       current_chunk = []
       current_size = 0

       for word in words:
           current_chunk.append(word)
           current_size += len(word) + 1

           if current_size >= size:
               chunks.append(" ".join(current_chunk))
               current_chunk = []
               current_size = 0

       if current_chunk:
           chunks.append(" ".join(current_chunk))

       return chunks
   ```
   - `size` defaults to **1000**, and the counter approximates characters by adding `len(word) + 1` per whitespace-tokenized word. It is not a token count or exact byte count.
   - Chunks are emitted as soon as the counter reaches or exceeds 1000; there is **no overlap, no sentence/paragraph awareness, and no page-boundary handling**. The trailing remainder is emitted as a final chunk, which can be very short.
4. **Embeddings**: ChromaDB computes embeddings via `DefaultEmbeddingFunction()` when documents are added/queried. No custom embedding model is configured or named in ShadRAG code, and no embedding dimension is passed explicitly.
5. **Vector storage**: `collection.add(documents=documents, ids=ids)` inserts all chunks in one call. IDs are deterministic per filename and chunk index: `f"{filename}_{i}"` (e.g., `product_faq.pdf_0`). The code passes **no metadata** argument (no source/category/page fields); only document text and ID are explicitly supplied. `print(...)` reports the number of chunks.

### Observed persisted state

Read-only inspection of the workspace's ChromaDB files (`chromadb/chroma.sqlite3` and `chromadb/<segment-uuid>/`) shows:

- Collection name `shadrag`, vector dimension `384`.
- Persisted collection schema records the default embedding function (`type: known`, `name: default`) and vector index configuration with HNSW space `l2`, `ef_construction=100`, `max_neighbors=16`, `ef_search=100`, `batch_size=100`, `sync_threshold=1000`, `resize_factor=1.2`, `num_threads=12`. These values come from ChromaDB defaults/config persistence; ShadRAG code does not set them.
- 12 embeddings with IDs:
  - `product_faq.pdf_0` through `product_faq.pdf_3`
  - `refund_policy.pdf_0` through `refund_policy.pdf_3`
  - `warranty_policy.pdf_0` through `warranty_policy.pdf_3`
- Stored metadata key is `chroma:document` for all 12 entries (the document text); there are no custom source/page metadata fields.

### Ingestion is manual

`load_documents` is defined in `support/rag.py` but is **never called** by views, models, signals, AppConfig, management commands, or tests anywhere else in the codebase. There is no `management/commands` directory. To populate a fresh store or rebuild, it must be called manually, e.g. from the repository root:

```bash
python manage.py shell -c "from support.rag import load_documents; load_documents()"
```

Cautions:

- `collection.add` fails if IDs already exist in the collection (duplicate IDs); there is no `upsert`, `delete`, or collection-reset logic in ShadRAG. Re-running against an already populated store is not handled by the code.
- Deleting `./chromadb` and re-running `load_documents` would rebuild from scratch (with the caveat that default embedding model availability/cache depends on ChromaDB). Back up first; this is an operational procedure, not implemented code.
- Importing `support.rag` happens at module import time and opens/creates `./chromadb` before `load_documents` is called.

## Vector Database: ChromaDB

- **Client**: `chromadb.PersistentClient(path="./chromadb")` created at `support/rag.py` import time. Persistence path is relative to the process working directory, not computed from Django `BASE_DIR`.
- **Embedding function**: `chromadb.utils.embedding_functions.DefaultEmbeddingFunction()` — ChromaDB's built-in default. ShadRAG does not configure a specific embedding model name; do not assume a particular model identifier beyond what ChromaDB's library provides. Observed persisted vector dimension is 384.
- **Collection**: `client.get_or_create_collection(name="shadrag", embedding_function=embedding_fn)` creates collection if missing or opens existing one. No custom distance metric, HNSW params, or metadata are passed by code; observed persisted HNSW space is `l2`.
- **Files**: `chromadb/chroma.sqlite3` (Chroma metadata/SQLite) plus segment directory with `data_level0.bin`, `header.bin`, `length.bin`, and `link_lists.bin` for the persisted vector index segment. (The workspace contains one segment UUID directory and one collection.)
- **Collection management**: none beyond `get_or_create_collection` at import; no admin UI, no API endpoint, no delete/reset/update command.
- **Failure coupling**: because initialization occurs at import time, a ChromaDB/PersistentClient error can break Django URL loading before any chat request. See [Troubleshooting](troubleshooting.md).

## Retrieval

`support/rag.py:search_knowledge_base(query)`:

```python
def search_knowledge_base(query):
    results = collection.query(query_texts=[query], n_results=3)

    if not results["documents"][0]:
        return "No relevant information found in company documents."

    matched_chunks = results["documents"][0]
    return "\n\n".join(matched_chunks)
```

Verified retrieval behavior:

- Fixed `n_results=3`; no parameter is exposed to vary result count.
- No metadata `where` filter, no score threshold, no distance/score output, no reranking, no MMR/deduplication.
- Returns plain joined text of the top 3 document strings with two newlines between them. It never returns filenames, IDs, scores, pages, or citation metadata.
- If `results["documents"][0]` is empty, returns the fixed string `"No relevant information found in company documents."`.
- No try/except in `rag.py`; exceptions from ChromaDB/embedding propagate to `support/tools.py:rag_knowledge`, then to the agent tool loop which catches them as error tool results when invoked through `execute_tool`.
- Query is whatever natural-language string the model puts in the `search_knowledge_base` tool `query` argument. There is no server-side query rewriting, validation, language detection, or length limit in code.
- Metadata handling: because ingestion stores no custom metadata, retrieval cannot filter by policy type or source. The model receives only concatenated chunk text.

## Agent Use of Retrieved Knowledge

1. `SUPPORT_SYSTEM_PROMPT` instructs Mira to call `search_knowledge_base` whenever the customer asks about refund policy/eligibility, warranty coverage/claims/limits, compressor/PCB/refrigerant coverage, product specs/features/usage, or other official documentation; it says not to answer policy questions from memory and not to use RAG for ordinary order/tracking/account info.
2. `SUPPORT_TOOLS` includes `search_knowledge_base` with required string `query`.
3. Mira calls it; `execute_tool` invokes `tools.rag_knowledge(query)` → returns `{"result": search_knowledge_base(query)}`.
4. `append_tool_result` serializes that dictionary into the `role: "tool"` message; next Ollama chat round sees the retrieved text and composes an answer.
5. The prompt says to use retrieved documents as source of truth, not invent conditions, explain in simple customer-friendly language, combine supported info, and say when information is missing/unavailable. It also states the knowledge base does not authorize Mira to approve/deny refunds or guarantee a specific warranty claim.

How documents contribute to support responses:

- **`product_faq.pdf`** supplies answers about energy-efficient temperature range (24–26°C), service interval (every 3 months), filter cleaning (every 2 weeks and procedure), installation/warranty condition (self-installation voids warranty; professional installation recommended), stabilizer sizing (4 KVA for 1.5 Ton, 5 KVA for 2 Ton), available cooling capacities (1/1.5/2 Ton), suitable room size (approx. 100–250 sq ft), and quick reference guidance.
- **`refund_policy.pdf`** supplies refund eligibility windows (30 days standard, 90 days consideration for damaged/defective), unused-product packaging condition, non-refundable installation charges, required request info (Order ID, reason, contact), 7–10 business day processing estimate for approved requests, original payment method rule, promotional exchange-only rule, custom/special-order non-refundable rules, customer-caused damage inspection/possible denial, and support handling guidelines.
- **`warranty_policy.pdf`** is intended by filename and prompt to supply warranty rules, but its extracted content is the refund policy text, not warranty coverage terms. In practice, retrieved chunks from this file duplicate refund-policy content and cannot answer questions like compressor/PCB/refrigerant warranty duration or coverage. The only warranty-related statement in the knowledge base is in `product_faq.pdf` ("self-installation voids the product warranty" and professional installation recommended). This is a source-document issue to fix outside this documentation (and then rebuild the ChromaDB collection).

## Limitations and Operational Notes

- **Manual ingestion only**: no signal, command, startup hook, or API triggers `load_documents`. Prebuilt `chromadb/` files exist in the inspected workspace with 12 chunks; a fresh store starts empty unless populated.
- **No reset/upsert/duplicate handling**: re-ingestion with same deterministic IDs via `collection.add` is not designed to be idempotent; updating a PDF requires handling the existing collection (remove/delete collection or persisted directory externally, or code changes) before re-adding.
- **Chunking quality**: approximate character budget 1000, whitespace split, no overlap, no boundary awareness, page concatenation; may split tables/sentences and produce short trailing chunks (observed 4 chunks per PDF, including a short final chunk for at least `product_faq.pdf`).
- **Embedding configuration**: relies on ChromaDB `DefaultEmbeddingFunction()` without explicit model selection; observed dimension 384. All PDFs are English; there is no explicit multilingual embedding configuration.
- **Retrieval transparency**: top-3 chunks joined as raw text; no source/page metadata, citations, scores, similarity threshold, or doc-type filtering. The model cannot cite exact policy sections from tool output beyond chunk text.
- **Warranty content mismatch**: `warranty_policy.pdf` contains refund-policy content; warranty coverage questions beyond "self-installation voids warranty" are not supported by the current knowledge base. The support prompt's explicit references to compressor/PCB/refrigerant warranty are expectations not backed by the ingested text.
- **Relative paths**: both `./chromadb` and `docs/policy/` are relative to the process CWD; run from repository root.
- **Import-time initialization**: importing `support.rag` (and therefore loading `support.urls`) opens ChromaDB; errors occur during startup/import, not on first chat. If `./chromadb` is missing/unwritable or Chroma initialization fails, fix that before server startup.
- **No RAG usage by manager/risk agents**: only Mira's support tool loop has `search_knowledge_base`; manager and risk prompts/tools do not query ChromaDB. Manager/risk only receive case summary, order/refund data, and risk statistics.
- **`tools.rag_knowledge` wrapper**: returns a dictionary `{"result": ...}`; direct `search_knowledge_base` returns a string. Be aware of the nesting when writing tests or adding callers.

## Related Documents

- [Architecture](architecture.md) — RAG retrieval sequence diagram.
- [AI Agent](ai-agent.md) — how Mira invokes tools and uses knowledge.
- [Tools](tools.md) — `search_knowledge_base` schema/examples/errors.
- [Troubleshooting](troubleshooting.md) — PDF/ChromaDB/empty retrieval issues.
- [Development](development.md) — how to add a PDF and rebuild the knowledge base.
