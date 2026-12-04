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

The assistant retrieves Orlando-specific excerpts, streams an answer from those excerpts as it is generated, and then prints the source URLs. Type `exit` to stop.

During crawling, embedding, or retrieval, the terminal displays an animated `Working.`, `Working..`, `Working...` status so a long operation is visibly active. During answer generation, streamed text replaces the indicator as soon as the first response token arrives. Completed municipality progress remains printed above the animation.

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
