# NIST Community Resilience

This project studies how U.S. municipalities describe resilience risks, plans, and resources on their official websites. It was developed for an academic collaboration involving Johns Hopkins University, Michigan State University, and researchers associated with the NIST Community Resilience Program.

Municipal information is difficult to analyze at scale because it is spread across webpages, planning documents, emergency guidance, and PDFs. This repository turns that scattered material into two reproducible workflows:

- **Analysis notebooks** for auditing the USCityURL dataset, exploring a bounded sample of municipal content, and reproducing project figures.
- **A local RAG assistant** for collecting documents from selected municipalities and asking geographically scoped questions about them.

The RAG workflow runs with local Ollama models and does not require a paid model API. Internet access is required when websites are crawled or the source dataset is refreshed.

## Start here

Follow [INSTALL.md](INSTALL.md) to create the Python environment, install the dependencies, and download the two Ollama models.

Follow [DEMO.md](DEMO.md) to build a small local database, ask a grounded question, reuse or expand the saved database, and refresh saved coverage.

The repository includes the saved CSV needed to reproduce the accessibility analysis:

- `datasets_USCityPipeline/USCityURL_audit.csv`

The chatbot does not use a generated pipeline CSV. It downloads the current original USCityURL dataset when a place or keyword is added. You do not need to run a notebook before trying it.

## How the pipeline works

```text
Live original USCityURL dataset
        ↓
Place and keyword scope
        ↓
Official-domain crawl and document extraction
        ↓
Cache, clean, deduplicate, and split text
        ↓
Local Ollama embeddings
        ↓
Chroma vector database
        ↓
Geographically scoped retrieval
        ↓
Local Ollama answer with source URLs
```

1. **Load the source directly.** A place or keyword command downloads the original USCityURL dataset once per process. The generated accessibility dataset is not an input to RAG.
2. **Choose a scope.** `INDEX_PLACES` controls the municipalities or states to include. `KEYWORDS` controls which discovered pages are relevant enough to collect.
3. **Discover municipal documents.** The crawler accepts a successful redirect from the listed homepage as the municipality's current official domain, then checks that site's sitemaps and internal links. It stays on that verified domain and follows `robots.txt` when a policy is available.
4. **Extract and cache content.** BeautifulSoup and lxml handle HTML; PyMuPDF handles searchable PDFs. Extracted pages are cached with ETag, Last-Modified, and content hashes so unchanged documents avoid repeated parsing.
5. **Prepare the index incrementally.** Documents are deduplicated and split into overlapping chunks. Only new chunk IDs are embedded with `embeddinggemma`; unchanged chunks retain their vectors. A pair manifest records which chunks belong to each municipality-keyword pair so targeted refreshes can safely remove stale content.
6. **Store searchable context.** Chroma stores vectors, text, source URLs, and municipality metadata under `Persistent_db/`.
7. **Resolve the question's geography.** A question can name a municipality, a `City, State` pair, or a state. Retrieval is limited to the matching indexed municipalities.
8. **Generate a grounded answer.** `llama3.2:3b` receives the retrieved excerpts and writes an answer using that context. The application prints the retrieved URLs for review.

If a municipality is unavailable or a keyword produces no usable content, the application records that result and continues with the context that is available.

## Main tools

| Tool | Role |
|---|---|
| pandas, Jupyter, Matplotlib | Dataset preparation, notebook analysis, and figures |
| Requests and HTTPX | Homepage auditing and concurrent webpage requests |
| BeautifulSoup, lxml, PyMuPDF | HTML and PDF text extraction |
| NLTK Snowball stemming | Keyword normalization and grammatical variants |
| Ollama | Local embeddings with `embeddinggemma` and answers with `llama3.2:3b` |
| LangChain and Chroma | Chunking, model integration, vector storage, and retrieval |
| FileLock | Prevents two interactive `app.py` sessions from changing the same local database |

## Analysis notebooks

The notebooks are in [Analysis Notebooks](<Analysis Notebooks>). They are optional for chatbot use because RAG reads the original USCityURL source directly.

| Notebook | Use it when you need to |
|---|---|
| [USCityURL_Dataset.ipynb](<Analysis Notebooks/USCityURL_Dataset.ipynb>) | Download USCityURL and run a new live homepage-accessibility audit for analysis |
| [USCityURL_Pipeline.ipynb](<Analysis Notebooks/USCityURL_Pipeline.ipynb>) | Reproduce the bounded Orlando document-analysis demo and the available multi-city comparison |
| [Reproduce_USCityURL_Accessibility.ipynb](<Analysis Notebooks/Reproduce_USCityURL_Accessibility.ipynb>) | Recreate the saved homepage-accessibility figure without rerunning the live audit |

### Reproduce the accessibility figure

After installing the Python environment, open `Analysis Notebooks/Reproduce_USCityURL_Accessibility.ipynb` and run all cells. It reads the committed audit CSV and writes:

```text
figures/USCityURL_Accessibility.png
```

Ollama and internet access are not required for this figure.

### Refresh the source data

Run `USCityURL_Dataset.ipynb` only when you intentionally want a new live audit. Website availability changes over time, so a refreshed CSV may not match the committed audit.

The notebook downloads the [UScityURL source data](https://github.com/caimeng2/UScityURL), tests each unique homepage, and writes the audit CSV. It does not create an intermediate RAG dataset or modify Chroma.


### Performance behavior

- A place or keyword command downloads and validates USCityURL once per process. Repeated source access in that process uses the in-memory snapshot.
- The 19,518-row runtime registry is cached after validation and atomically replaced after changes. Repeated questions do not re-read it from disk.
- Municipality matching uses one precompiled exact-name matcher, prepared before the question prompt, instead of scanning every municipality for every question.
- Crawls run across municipalities and pages concurrently within the configured connection limits. The default four page workers per municipality performed better than eight in the measured Orlando workflow and is less aggressive toward municipal servers.
- Text is embedded in batches of 128. Benchmarks with 224 representative chunks showed no material benefit from larger batches, so the bounded value is retained.
- Chroma receives precomputed vectors in bounded batches. Existing chunk IDs prevent unchanged text from being embedded again.
- Ollama installation and both required models are checked with one subprocess call. One chat client is reused for the interactive session, and both models remain loaded for the configured keep-alive period.
- Ordinary questions use a compact evidence-grounding prompt. The full resilience-planning instructions are added only when the user explicitly requests a plan, and broad-scope synthesis instructions are added only for multi-municipality questions.
- Generated answers stream to the terminal as they are produced instead of waiting for the complete response.
- Plain `python app.py` performs no source download or crawl. Question time consists of scope resolution, Chroma retrieval, and local answer generation.

Live website speed varies with municipal servers, redirects, rate limits, document sizes, and the requested scope. Raising worker counts cannot guarantee a faster run and may cause throttling.

On the measured Orlando/flood workflow, a fresh crawl and database build took approximately **26–36 seconds**, and an unchanged targeted refresh took approximately **9–11 seconds**. Answering from the saved database without a crawl took approximately **4–5 seconds after the prompt** with the local models already loaded; a cold `python app.py` launch plus the first answer took approximately **11 seconds**. These are estimates, not fixed guarantees.

## Local files and persistence

`Persistent_db/` is generated locally and ignored by Git. It contains:

| Path | Contents |
|---|---|
| `chroma/` | Vectors, chunk text, source URLs, and municipality metadata |
| `document_cache/` | Extracted pages and HTTP revalidation metadata |
| `municipality_status.csv` | Per-municipality crawl and indexing status |
| `build_state.json` | Live-source hash, model, scope, and build state |
| `pair_chunks.json` | Chunk membership for targeted municipality-keyword refreshes |
| `embedding_model.txt` | Embedding model used for the current index |

Do not commit this directory. It contains generated, machine-local state and cached live content.

The default worker settings target a modern high-performance laptop. They can be changed in `Chatbot pipeline/setting.py`. Broad scopes and `"all"` keyword mode can require substantial time, memory, and network traffic.

## Project structure

| Path | Purpose |
|---|---|
| [app.py](app.py) | Root command-line entry point and interactive question loop |
| [Chatbot pipeline/rag.py](<Chatbot pipeline/rag.py>) | Crawling, extraction, caching, indexing, retrieval, and answer generation |
| [Chatbot pipeline/setting.py](<Chatbot pipeline/setting.py>) | Paths, scope, models, crawl limits, and retrieval settings |
| [Analysis Notebooks](<Analysis Notebooks>) | Dataset, analysis, and figure-reproduction notebooks |
| [datasets_USCityPipeline](datasets_USCityPipeline) | Committed homepage-accessibility audit used by the analysis notebooks |
| [figures](figures) | Reproducible project figures |
| [requirements.txt](requirements.txt) | Python dependencies for both workflows |

## Limitations

- Results reflect the municipal content available when the sites were crawled, not a permanent snapshot of current policy.
- Existing pairs change only through an explicit `--refresh` or `--new`; plain startup never tests website freshness.
- Municipal sites can block requests, change structure, redirect pages, or publish scanned PDFs without searchable text.
- Keyword-first discovery can miss a relevant page when the concept is not visible in its URL, title, incoming link text, or extracted text.
- The model answers from retrieved municipal excerpts. Source URLs should still be reviewed before using an answer in research or decision-making.

## Troubleshooting

- **Missing Python module:** Run `python -m pip install -r requirements.txt` in the environment from [INSTALL.md](INSTALL.md).
- **Ollama model error:** Run `ollama pull embeddinggemma` and `ollama pull llama3.2:3b`.
- **No usable embeddings:** Build a scope with both a place and keyword, for example `python app.py --new --place "Orlando, Florida" --keyword flood`.
- **Another session is running:** Exit the other `app.py` process before starting a new one.
- **A place cannot be added:** Confirm that it exists in the original USCityURL dataset and that the source can be downloaded.
- **Notebook path or kernel error:** Open the notebook from the cloned repository and select the environment created in [INSTALL.md](INSTALL.md).

## Research focus

The project asks how municipal URLs can be turned into a reproducible text dataset, which metadata make that dataset maintainable, and what the collected documents reveal about local resilience goals, risks, barriers, and planning priorities.
