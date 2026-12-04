import io
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Chatbot pipeline"))

import rag  # noqa: E402


class InteractiveBuffer(io.StringIO):
    def isatty(self) -> bool:
        return True


class WorkingIndicatorTests(unittest.TestCase):
    def test_noninteractive_output_uses_plain_lines(self) -> None:
        output = io.StringIO()

        with rag.WorkingIndicator(stream=output) as progress:
            progress.write("Finished one municipality.")

        self.assertEqual(
            output.getvalue(),
            "Working...\nFinished one municipality.\n",
        )

    def test_interactive_output_cycles_through_one_to_three_dots(self) -> None:
        output = InteractiveBuffer()

        with rag.WorkingIndicator(interval=0.01, stream=output):
            time.sleep(0.04)

        rendered = output.getvalue()
        self.assertIn("Working.", rendered)
        self.assertIn("Working..", rendered)
        self.assertIn("Working...", rendered)

    def test_stop_is_safe_before_context_exit(self) -> None:
        output = InteractiveBuffer()

        with rag.WorkingIndicator(interval=0.01, stream=output) as progress:
            progress.stop()

        rendered = output.getvalue()
        self.assertIn("Working.", rendered)


class AnswerPromptTests(unittest.TestCase):
    def test_regular_question_uses_only_compact_base_prompt(self) -> None:
        messages = rag.build_answer_messages(
            "Orlando, Florida",
            "Flood evidence.",
            "What flood resources are documented?",
            broad_scope=False,
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].content, rag.BASE_ANSWER_PROMPT)
        self.assertNotIn(rag.PLANNING_ANSWER_PROMPT, [message.content for message in messages])
        self.assertIn("Orlando, Florida", messages[-1].content)

    def test_explicit_plan_request_keeps_full_planning_prompt(self) -> None:
        messages = rag.build_answer_messages(
            "Orlando, Florida",
            "Flood evidence.",
            "Create a flood resilience plan for Orlando.",
            broad_scope=False,
        )

        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[1].content, rag.PLANNING_ANSWER_PROMPT)
        self.assertIn("1. Scope and context", messages[1].content)
        self.assertIn("8. Evidence gaps and next steps", messages[1].content)

        for question in (
            "Draft a plan for hurricane recovery.",
            "Provide a community resilience plan.",
            "Design a flood mitigation plan for Orlando.",
        ):
            with self.subTest(question=question):
                self.assertTrue(rag.question_requests_plan(question))

    def test_question_about_existing_plan_does_not_request_generated_plan(self) -> None:
        self.assertFalse(
            rag.question_requests_plan("Does Orlando have an adopted resilience plan?")
        )

    def test_broad_question_adds_only_broad_scope_instruction(self) -> None:
        messages = rag.build_answer_messages(
            "Florida",
            "Evidence from several cities.",
            "Compare documented flood resources.",
            broad_scope=True,
        )

        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[1].content, rag.BROAD_SCOPE_ANSWER_PROMPT)

    def test_answer_streams_with_passed_reusable_client(self) -> None:
        vector_store = Mock()
        vector_store.similarity_search.return_value = [
            rag.Document(
                page_content="Flood evidence.",
                metadata={"url": "https://orlando.example/flood", "geoid": "1"},
            )
        ]
        cities = pd.DataFrame([{"GEOID": "1"}])
        llm = Mock()
        llm.stream.return_value = [Mock(content="Flood "), Mock(content="response.")]
        streamed: list[str] = []

        answer, sources = rag.answer_question(
            vector_store,
            cities,
            "Orlando, Florida",
            "What is documented?",
            llm=llm,
            on_token=streamed.append,
        )

        self.assertEqual(answer, "Flood response.")
        self.assertEqual(streamed, ["Flood ", "response."])
        self.assertEqual(sources, ["https://orlando.example/flood"])
        llm.stream.assert_called_once()
        llm.invoke.assert_not_called()


class OfficialHomepageRedirectTests(unittest.TestCase):
    def test_redirect_resolution_is_not_specific_to_tampa(self) -> None:
        response = Mock(
            ok=True,
            history=[Mock()],
            url="https://current-city.gov/home?from=old-domain",
        )
        session = Mock()
        session.get.return_value = response

        resolved = rag.resolve_official_homepage(
            session, "http://legacy-city.example/"
        )

        self.assertEqual(resolved, "https://current-city.gov/home")

    def test_successful_redirect_becomes_official_homepage(self) -> None:
        response = Mock(
            ok=True,
            history=[Mock()],
            url="https://www.tampa.gov/?utm_source=alias",
        )
        session = Mock()
        session.get.return_value = response

        resolved = rag.resolve_official_homepage(
            session, "https://tampagov.net/"
        )

        self.assertEqual(resolved, "https://www.tampa.gov/")
        session.get.assert_called_once_with(
            "https://tampagov.net/",
            allow_redirects=True,
            stream=True,
            timeout=rag.REQUEST_TIMEOUT,
        )
        response.close.assert_called_once_with()

    def test_unverified_redirect_does_not_change_official_homepage(self) -> None:
        response = Mock(
            ok=False,
            history=[Mock()],
            url="https://unexpected.example/",
        )
        session = Mock()
        session.get.return_value = response

        resolved = rag.resolve_official_homepage(
            session, "https://city.example/"
        )

        self.assertEqual(resolved, "https://city.example/")

    def test_crawl_uses_verified_final_domain_for_all_followup_work(self) -> None:
        response = Mock(
            ok=True,
            history=[Mock()],
            url="https://www.tampa.gov/?utm_source=alias",
        )
        session = MagicMock()
        session.__enter__.return_value = session
        session.get.return_value = response

        with (
            patch.object(rag.requests, "Session", return_value=session),
            patch.object(rag, "robots_policy", return_value=None) as robots,
            patch.object(rag, "sitemap_pages", return_value=[]) as sitemap,
            patch.object(rag, "keyword_seed_urls", return_value=[]),
            patch.object(
                rag,
                "crawl_pages",
                new=AsyncMock(return_value=([], [], 1)),
            ) as crawl_pages,
        ):
            documents, errors = rag.crawl_municipality(
                "https://tampagov.net/", ("flood",)
            )

        self.assertEqual(documents, [])
        self.assertEqual(errors, [])
        robots.assert_called_once_with(session, "https://www.tampa.gov/")
        sitemap.assert_called_once_with(
            session,
            "https://www.tampa.gov/",
            "tampa.gov",
            None,
        )
        initial_urls, official_host, _, keywords = crawl_pages.await_args.args
        self.assertEqual(initial_urls, ["https://www.tampa.gov/"])
        self.assertEqual(official_host, "tampa.gov")
        self.assertEqual(keywords, ("flood",))


class RefreshScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cities = pd.DataFrame([
            {
                "GEOID": "1",
                "MUNICIPALITY": "Orlando",
                "STATE": "Florida",
                "WEBSITE_URL": "https://orlando.example/",
            },
            {
                "GEOID": "2",
                "MUNICIPALITY": "Tampa",
                "STATE": "Florida",
                "WEBSITE_URL": "https://tampa.example/",
            },
        ])
        self.settings = (
            patch.object(rag, "source_snapshot", return_value=(self.cities, "hash")),
            patch.object(
                rag,
                "INDEX_PLACES",
                ("Orlando, Florida", "Tampa, Florida"),
            ),
            patch.object(rag, "KEYWORDS", ("flood", "hurricane")),
        )
        for setting in self.settings:
            setting.start()

    def tearDown(self) -> None:
        for setting in reversed(self.settings):
            setting.stop()

    def test_place_only_refreshes_all_saved_keywords_for_that_place(self) -> None:
        self.assertEqual(
            rag.resolve_refresh_pairs(("Orlando, Florida",), ()),
            {("1", "flood"), ("1", "hurrican")},
        )

    def test_keyword_only_refreshes_all_saved_places_for_that_keyword(self) -> None:
        self.assertEqual(
            rag.resolve_refresh_pairs((), ("flood",)),
            {("1", "flood"), ("2", "flood")},
        )

    def test_empty_selectors_refresh_the_entire_saved_scope(self) -> None:
        self.assertEqual(
            rag.resolve_refresh_pairs((), ()),
            {
                ("1", "flood"),
                ("1", "hurrican"),
                ("2", "flood"),
                ("2", "hurrican"),
            },
        )

    def test_refresh_rejects_values_outside_saved_scope(self) -> None:
        with self.assertRaisesRegex(ValueError, "not in the saved scope"):
            rag.resolve_refresh_pairs(("Orlando, Florida",), ("fire",))


if __name__ == "__main__":
    unittest.main()
