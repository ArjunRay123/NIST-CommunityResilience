# NIST Community Resilience

This project studies how U.S. municipalities describe resilience risks, plans, and resources on their official websites. It was developed for an academic collaboration involving Johns Hopkins University, Michigan State University, and researchers associated with the NIST Community Resilience Program.

Municipal information is difficult to analyze at scale because it is spread across webpages, planning documents, emergency guidance, and PDFs. This repository turns that scattered material into two reproducible workflows:

- **Analysis notebooks** for auditing the USCityURL dataset, exploring a bounded sample of municipal content, and reproducing project figures.
- **A local RAG assistant** for collecting documents from selected municipalities and asking geographically scoped questions about them.

The RAG workflow runs with local Ollama models and does not require a paid model API. Internet access is required when websites are crawled or the source dataset is refreshed.

## Start here

Follow [INSTALL.md](INSTALL.md) to create the Python environment, install the dependencies, and download the two Ollama models.

The repository already includes the CSV files needed by the chatbot:

- `datasets_USCityPipeline/USCityURL_audit.csv`
- `datasets_USCityPipeline/USCityURL_Pipeline.csv`

You do not need to run a notebook before trying the RAG assistant.

## Demo workflow

### 1. Build a small local database

From the repository root, create a clean Orlando database limited to flood-related content:

```bash
python app.py --update --place "Orlando, Florida" --keyword flood
```

`--update` clears the existing local index and saved scope before applying the new place and keyword. The command then:

1. Finds Orlando's audited official website in the supplied pipeline CSV.
2. Crawls relevant pages on the official municipal domain.
3. Extracts usable HTML and searchable PDF text.
4. Splits the text into chunks and embeds it with Ollama.
5. Stores the chunks and municipality metadata in a local Chroma database.
6. Opens an interactive question prompt.

The first build can take time because it contacts the live website and creates embeddings locally.

### 2. Ask a grounded question

At the prompt, try:

```text
What flood-related information, maps, and resources does Orlando provide?
```

The assistant retrieves Orlando-specific excerpts, generates an answer from those excerpts, and prints the source URLs. Type `exit` to stop.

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

## How the pipeline works

```text
Supplied USCityURL CSVs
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

1. **Start with audited websites.** The supplied pipeline CSV contains municipality names, states, GEOIDs, and official website URLs whose homepages returned usable HTML during the saved audit.
2. **Choose a scope.** `INDEX_PLACES` controls the municipalities or states to include. `KEYWORDS` controls which discovered pages are relevant enough to collect.
3. **Discover municipal documents.** The crawler checks the official site, available sitemaps, and internal links. It stays on the official domain and follows `robots.txt` when a policy is available.
4. **Extract and cache content.** BeautifulSoup and lxml handle HTML; PyMuPDF handles searchable PDFs. Extracted pages are cached and revalidated so unchanged documents do not need to be processed from scratch.
5. **Prepare the index.** Documents are deduplicated, split into overlapping chunks, and embedded locally with `embeddinggemma`.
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

The notebooks are in [Analysis Notebooks](<Analysis Notebooks>). They are optional for normal chatbot use because the required CSVs are already committed.

| Notebook | Use it when you need to |
|---|---|
| [USCityURL_Dataset.ipynb](<Analysis Notebooks/USCityURL_Dataset.ipynb>) | Download USCityURL again, run a new live homepage audit, replace the supplied CSVs, and synchronize the configured RAG scope |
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

The notebook downloads the [UScityURL source data](https://github.com/caimeng2/UScityURL), tests each unique homepage, writes the audit and pipeline CSVs, and synchronizes the RAG database for the scope in `Chatbot pipeline/setting.py`. A changed pipeline CSV clears the old Chroma index and document cache before rebuilding the configured scope.

## Places, keywords, and updates

Settings live in [setting.py](<Chatbot pipeline/setting.py>), but the command-line flags are the simplest way to change them.

| Command | Effect |
|---|---|
| `python app.py --place "Tampa, Florida"` | Add one exact municipality |
| `python app.py --place Florida` | Add every available municipality in a state |
| `python app.py --keyword hurricane` | Add a keyword to the selected places |
| `python app.py --place "Tampa, Florida" --keyword hurricane` | Add a place and keyword together |
| `python app.py --update` | Delete the local index and cache, then clear the saved place and keyword scope |
| `python app.py` | Reopen an existing database without rebuilding it |

Important behavior:

- `INDEX_PLACES = ("all",)` selects every municipality in the pipeline CSV.
- `KEYWORDS = ("all",)` disables keyword filtering.
- Using `"all"` for both can create a very large crawl.
- Multiple keywords use OR matching.
- Stemming includes forms such as `flood`, `flooded`, `flooding`, and `floodplain`, but it does not invent conceptual synonyms. Add both `flood` and `stormwater` when both concepts matter.
- Additive commands retain completed coverage. Use `--update` only when you want to start over.

Common discovery keywords include `flood`, `hurricane`, `wildfire`, `tornado`, `emergency`, `rain`, `resilience`, `hazard mitigation`, and `comprehensive plan`.

## Local files and persistence

`Persistent_db/` is generated locally and ignored by Git. It contains:

| Path | Contents |
|---|---|
| `chroma/` | Vectors, chunk text, source URLs, and municipality metadata |
| `document_cache/` | Extracted pages and HTTP revalidation metadata |
| `municipality_status.csv` | Per-municipality crawl and indexing status |
| `build_state.json` | Dataset hash, model, scope, and build state |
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
| [datasets_USCityPipeline](datasets_USCityPipeline) | Committed audit and pipeline-ready CSV files |
| [figures](figures) | Reproducible project figures |
| [requirements.txt](requirements.txt) | Python dependencies for both workflows |

## Limitations

- Results reflect the municipal content available when the sites were crawled, not a permanent snapshot of current policy.
- Municipal sites can block requests, change structure, redirect pages, or publish scanned PDFs without searchable text.
- Keyword-first discovery can miss a relevant page when the concept is not visible in its URL, title, incoming link text, or extracted text.
- The model answers from retrieved municipal excerpts. Source URLs should still be reviewed before using an answer in research or decision-making.

## Troubleshooting

- **Missing Python module:** Run `python -m pip install -r requirements.txt` in the environment from [INSTALL.md](INSTALL.md).
- **Ollama model error:** Run `ollama pull embeddinggemma` and `ollama pull llama3.2:3b`.
- **No usable embeddings:** Build a scope with both a place and keyword, for example `python app.py --update --place "Orlando, Florida" --keyword flood`.
- **Another session is running:** Exit the other `app.py` process before starting a new one.
- **A place cannot be added:** Confirm that it exists in `datasets_USCityPipeline/USCityURL_Pipeline.csv`.
- **Notebook path or kernel error:** Open the notebook from the cloned repository and select the environment created in [INSTALL.md](INSTALL.md).

## Research focus

The project asks how municipal URLs can be turned into a reproducible text dataset, which metadata make that dataset maintainable, and what the collected documents reveal about local resilience goals, risks, barriers, and planning priorities.
