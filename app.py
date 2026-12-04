"""Terminal entry point for the local USCityURL municipal RAG assistant."""

import argparse
import sys
from pathlib import Path

# The RAG implementation is kept in its own workflow directory while this
# root-level file remains the command-line entry point.
CHATBOT_PIPELINE_DIR = Path(__file__).resolve().parent / "Chatbot pipeline"
sys.path.insert(0, str(CHATBOT_PIPELINE_DIR))

from filelock import FileLock, Timeout

from rag import (
    DEFAULT_EMBED_MODEL,
    DEFAULT_LLM_MODEL,
    WorkingIndicator,
    add_keyword_to_settings,
    add_place_to_settings,
    answer_question,
    create_chat_model,
    has_index_configuration,
    open_vector_store,
    resolve_refresh_pairs,
    resolve_scope,
    start_new_database,
    sync_database_if_needed,
    verify_database_ready,
    verify_ollama_models,
    warm_scope_resolver,
)
from setting import MAIN_LOCK_FILE, PERSISTENT_DIR


def main() -> None:
    """Incrementally update requested coverage, then answer scoped questions."""
    parser = argparse.ArgumentParser(description="Local USCityURL municipal RAG assistant")
    parser.add_argument(
        "--new",
        action="store_true",
        help="delete generated RAG data and reset the saved place and keyword scope",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="recrawl a saved scope; omitted place or keyword dimensions mean all saved values",
    )
    parser.add_argument(
        "--add-place", "--place",
        dest="places",
        action="append",
        default=[],
        metavar="PLACE",
        help="append a state or municipality to INDEX_PLACES and update Chroma",
    )
    parser.add_argument(
        "--add-keyword", "--keyword",
        dest="keywords",
        action="append",
        default=[],
        metavar="KEYWORD",
        help="append a crawl keyword to KEYWORDS and update Chroma",
    )
    args = parser.parse_args()

    if args.new and args.refresh:
        parser.error("--new and --refresh cannot be used together")

    if args.new:
        start_new_database()
        print("Cleared the persistent database and reset all places and keywords.")

    refresh_pairs: set[tuple[str, str]] = set()
    if args.refresh:
        try:
            refresh_pairs = resolve_refresh_pairs(
                tuple(args.places), tuple(args.keywords)
            )
        except ValueError as error:
            parser.error(str(error))
        print(f"Selected {len(refresh_pairs):,} saved place-keyword pair(s) for refresh.")

    if not args.refresh:
        for place in args.places:
            try:
                added = add_place_to_settings(place)
                print(f"{'Added' if added else 'Already present'}: {place}")
            except ValueError:
                print(
                    f"Could not add {place}: it does not exist in the live USCityURL source. "
                    "Continuing to question mode."
                )
        for keyword in args.keywords:
            try:
                added = add_keyword_to_settings(keyword)
                print(f"{'Added keyword' if added else 'Keyword already present'}: {keyword}")
            except ValueError as error:
                print(f"Could not add keyword: {error}. Continuing to question mode.")

    should_update = bool(args.places or args.keywords or refresh_pairs)

    if not has_index_configuration():
        if should_update:
            sync_database_if_needed(DEFAULT_EMBED_MODEL)
        print(
            "Persistent database is empty. Add at least one place and one keyword, "
            "or use 'all' for an unfiltered scope."
        )
        return

    verify_ollama_models(DEFAULT_EMBED_MODEL, DEFAULT_LLM_MODEL)

    # Add flags persist their values in setting.py before synchronizing the
    # newly requested place-keyword coverage.
    if should_update:
        sync_database_if_needed(
            DEFAULT_EMBED_MODEL,
            refresh_pairs=refresh_pairs,
        )
    else:
        verify_database_ready(DEFAULT_EMBED_MODEL)
    vector_store = open_vector_store(DEFAULT_EMBED_MODEL)
    warm_scope_resolver()
    llm = create_chat_model(DEFAULT_LLM_MODEL)

    print("Persistent database is current. Ask a question, or type 'exit'.")

    while True:
        question = input("\nQuestion: ").strip()
        if question.casefold() in {"exit", "quit"}:
            break
        if not question:
            continue

        try:
            cities, scope_label, missing_context = resolve_scope(question)
        except ValueError as error:
            print(f"Cannot answer: {error}")
            continue
        for place in missing_context:
            print(f"No context available for {place}; skipping it.")
        print(f"Geographic scope: {scope_label} ({len(cities):,} municipalities)")
        answer_started = False
        indicator = WorkingIndicator()

        def stream_token(token: str) -> None:
            nonlocal answer_started
            if not answer_started:
                indicator.stop()
                print("\nAnswer:")
                answer_started = True
            print(token, end="", flush=True)

        with indicator:
            answer, sources = answer_question(
                vector_store,
                cities,
                scope_label,
                question,
                llm=llm,
                on_token=stream_token,
            )
        if answer_started:
            print()
        else:
            print(f"\nAnswer:\n{answer}")
        if sources:
            print("\nRetrieved sources:")
            for url in sources:
                print(f"- {url}")


if __name__ == "__main__":
    # Keep one interactive process in control of the local models and database.
    # The operating-system lock is released automatically on exit or Ctrl-C.
    PERSISTENT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(MAIN_LOCK_FILE), timeout=0):
            main()
    except Timeout:
        raise SystemExit(
            "Another app.py session is already running. Exit that session first."
        ) from None
