# NIST Community Resilience

This project studies how U.S. municipalities describe resilience risks, plans, and resources on their official websites. It was developed for an academic collaboration involving Johns Hopkins University, Michigan State University, and researchers associated with the NIST Community Resilience Program.

Municipal information is difficult to analyze at scale because it is spread across webpages, planning documents, emergency guidance, and PDFs. This repository turns that scattered material into two reproducible workflows:

- **Analysis notebooks** for auditing the USCityURL dataset, exploring a bounded sample of municipal content, and reproducing project figures.
- **A local RAG assistant** for collecting documents from selected municipalities and asking geographically scoped questions about them.

The RAG workflow runs with local Ollama models and does not require a paid model API. Internet access is required when websites are crawled or the source dataset is refreshed.

## Start here

Follow [INSTALL.md](INSTALL.md) to create the Python environment, install the dependencies, and download the two Ollama models.

The repository includes the saved CSV needed to reproduce the accessibility analysis:

- `datasets_USCityPipeline/USCityURL_audit.csv`

The chatbot does not use a generated pipeline CSV. It downloads the current original USCityURL dataset when a place or keyword is added. You do not need to run a notebook before trying it.

## Demo workflow

### 1. Build a small local database

From the repository root, start a new Orlando database limited to flood-related content:

```bash
python app.py --new --place "Orlando, Florida" --keyword flood
```

`--new` deletes the generated local database and resets the saved place and keyword scope before the other arguments are applied. The command then:

1. Downloads the original USCityURL registry once and finds Orlando's current listed website.
2. Crawls relevant pages on the official municipal domain.
3. Extracts usable HTML and searchable PDF text.
4. Splits the text into chunks and embeds it with Ollama.
5. Stores the chunks and municipality metadata in a local Chroma database.
6. Opens an interactive question prompt.

Inaccessible or missing websites are recorded and skipped without stopping other municipalities. The first build can take time because it contacts the live website and creates embeddings locally.

### 2. Ask a grounded question

At the prompt, try:

```text
What flood-related information, maps, and resources does Orlando provide?
```

The assistant retrieves Orlando-specific excerpts, generates an answer from those excerpts, and prints the source URLs. Type `exit` to stop.

During crawling, embedding, retrieval, or answer generation, the terminal displays an animated `Working.`, `Working..`, `Working...` status so a long operation is visibly active. Completed municipality progress remains printed above the animation.

### 3. Reuse the saved database

```bash
python app.py
```

This opens the existing database without crawling again. Plain `python app.py` does not build missing coverage, so run the build command first.

### 4. Expand the demo

Add Tampa and a new hurricane keyword:

```bash
python app.py --place "Tampa, Florida" --keyword hurricane
```

Existing Orlando coverage is retained. Orlando receives the new keyword, and the new Tampa scope receives all configured keywords. You can then ask:

```text
Compare the flood and hurricane preparedness resources available in Orlando and Tampa, Florida.
```

### 5. Refresh one saved pair

Recrawl only Orlando's saved flood coverage without changing Tampa or any other keyword:

```bash
python app.py --refresh --place "Orlando, Florida" --keyword flood
```

The refresh revalidates cached pages, discovers currently matching pages, embeds only new or changed chunks, and deletes obsolete flood-only chunks. Chunks shared with another saved keyword remain available.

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

## Places, keywords, and updates

Settings live in [setting.py](<Chatbot pipeline/setting.py>), but the command-line flags are the simplest way to change them.

| Command | Effect |
|---|---|
| `python app.py --new` | Delete generated RAG data, reset all places and keywords, and exit with an empty configuration |
| `python app.py --new --place "Orlando, Florida" --keyword flood` | Start a completely new scoped database |
| `python app.py --refresh --place "Orlando, Florida" --keyword flood` | Recrawl and replace only an existing Orlando–flood pair |
| `python app.py --refresh --place "Orlando, Florida"` | Recrawl every saved keyword for Orlando |
| `python app.py --refresh --keyword hurricane` | Recrawl hurricane content for every saved place |
| `python app.py --refresh` | Recrawl the entire saved place-keyword scope |
| `python app.py --place "Tampa, Florida"` | Add one exact municipality |
| `python app.py --place Florida` | Add every listed municipality in a state; unavailable websites are skipped |
| `python app.py --keyword hurricane` | Add a keyword to the selected places |
| `python app.py --place "Tampa, Florida" --keyword hurricane` | Add a place and keyword together |
| `python app.py` | Reopen an existing database without rebuilding it |

Important behavior:

- `--new` permanently deletes the generated contents of `Persistent_db/`. They can be rebuilt from the live source, but the previous local index is not recoverable unless it was backed up.
- `--new` resets `INDEX_PLACES` and `KEYWORDS` to empty tuples. Place and keyword flags later in the same command are then applied to the empty scope.
- `--new` by itself does not download USCityURL, crawl websites, start Ollama, or create embeddings.
- `--refresh` does not add places or keywords. Every requested value must already exist in the saved scope.
- With both `--place` and `--keyword`, `--refresh` updates their Cartesian product. With only places, it updates every saved keyword for those places. With only keywords, it updates those keywords for every saved place. With neither, it updates the entire saved scope.
- `--new` and `--refresh` cannot be used together. A new build is already a complete refresh of the supplied scope.
- `INDEX_PLACES = ("all",)` selects every municipality in the live source.
- `KEYWORDS = ("all",)` disables keyword filtering.
- Using `"all"` for both can create a very large crawl.
- Multiple keywords use OR matching.
- Stemming includes forms such as `flood`, `flooded`, `flooding`, and `floodplain`, but it does not invent conceptual synonyms. Add both `flood` and `stormwater` when both concepts matter.
- Additive commands retain completed coverage. Repeating an already completed command does not recrawl or re-embed it.
- Source metadata is synchronized when place, keyword, or refresh flags are used, but existing webpage content is not recrawled automatically. Use `--refresh` for some or all of the saved scope, or `--new` for a full reset.
- Plain `python app.py` performs no network refresh and opens the saved database immediately.

Common discovery keywords include `flood`, `hurricane`, `wildfire`, `tornado`, `emergency`, `rain`, `resilience`, `hazard mitigation`, and `comprehensive plan`.

### Start over with `--new`

Use `--new` when you intentionally want to discard the current generated index and saved scope:

```bash
python app.py --new
```

This removes every generated file and directory inside `Persistent_db/` except the lock held by the running command. It also writes `INDEX_PLACES = ()` and `KEYWORDS = ()` to `setting.py`, then exits. It does not delete the committed audit CSV, notebooks, figures, source code, or the remote USCityURL dataset.

To clear and rebuild in one command, include the new scope:

```bash
python app.py --new --place "Orlando, Florida" --keyword flood
```

`--new` is processed before all place and keyword arguments regardless of where it appears in the command. The previous generated index is not retained or moved to Trash.

### Refresh saved pairs with `--refresh`

Use `--refresh` when municipal webpage content may have changed but you do not want to rebuild unrelated pairs:

```bash
python app.py --refresh --place "Orlando, Florida" --keyword flood
```

Any supplied place or keyword must already be present in `INDEX_PLACES` or `KEYWORDS`. The command downloads current USCityURL metadata, crawls only the resolved pairs, conditionally revalidates cached pages, and creates replacement chunk sets for those pairs. Unchanged chunks keep their existing vectors, new or changed chunks are embedded, and obsolete chunks are deleted only when no other pair references them.

You can omit either dimension to refresh all saved values in that dimension:

```bash
# Every saved keyword for Orlando
python app.py --refresh --place "Orlando, Florida"

# Hurricane for every saved place
python app.py --refresh --keyword hurricane

# Every saved place-keyword pair
python app.py --refresh
```

If the refresh cannot read the website, the application records the error and retains previously stored chunks rather than destroying the last usable context. It does not scan unrelated unavailable municipalities to see whether they have become accessible. Plain `python app.py` never refreshes content.

### Performance behavior

- A place or keyword command downloads and validates USCityURL once per process. Repeated source access in that process uses the in-memory snapshot.
- The 19,518-row runtime registry is cached after validation and atomically replaced after changes. Repeated questions do not re-read it from disk.
- Municipality matching uses one precompiled exact-name matcher, prepared before the question prompt, instead of scanning every municipality for every question.
- Crawls run across municipalities and pages concurrently within the configured connection limits. The default four page workers per municipality performed better than eight in the measured Orlando workflow and is less aggressive toward municipal servers.
- Text is embedded in batches of 128. Benchmarks with 224 representative chunks showed no material benefit from larger batches, so the bounded value is retained.
- Chroma receives precomputed vectors in bounded batches. Existing chunk IDs prevent unchanged text from being embedded again.
- Ollama installation and both required models are checked with one subprocess call. Models remain loaded for the configured keep-alive period.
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
