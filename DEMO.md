# NIST Community Resilience — Demo Workflow

Complete the setup in [INSTALL.md](INSTALL.md) before starting this demo.

## 1. Build a Small Local Database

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

## 2. Ask a Grounded Question

At the prompt, try:

```text
What flood-related information, maps, and resources does Orlando provide?
```

The assistant retrieves Orlando-specific excerpts, generates an answer from those excerpts, and prints the source URLs. Type `exit` to stop.

During crawling, embedding, retrieval, or answer generation, the terminal displays an animated `Working.`, `Working..`, `Working...` status so a long operation is visibly active. Completed municipality progress remains printed above the animation.

## 3. Reuse the Saved Database

```bash
python app.py
```

This opens the existing database without crawling again. Plain `python app.py` does not build missing coverage, so run the build command first.

## 4. Expand the Demo

Add Tampa and a new hurricane keyword:

```bash
python app.py --place "Tampa, Florida" --keyword hurricane
```

Existing Orlando coverage is retained. Orlando receives the new keyword, and the new Tampa scope receives all configured keywords. You can then ask:

```text
Compare the flood and hurricane preparedness resources available in Orlando and Tampa, Florida.
```

## 5. Refresh One Saved Pair

Recrawl only Orlando's saved flood coverage without changing Tampa or any other keyword:

```bash
python app.py --refresh --place "Orlando, Florida" --keyword flood
```

The refresh revalidates cached pages, discovers currently matching pages, embeds only new or changed chunks, and deletes obsolete flood-only chunks. Chunks shared with another saved keyword remain available.
