from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock

from app.core.retrieval import DocumentIndex, checked_answer, document_answer


class MemoryStore:
    def __init__(self):
        self.rows = {}
        self.embedded = []
        self.fail = False

    def get(self, where, include):
        return {"ids": [key for key, (_, meta) in self.rows.items()
                        if meta["source"] == where["source"]]}

    def add_texts(self, texts, metadatas, ids):
        for key, text, meta in zip(ids, texts, metadatas):
            self.rows[key] = (text, meta)
            self.embedded.append(text)
            if self.fail:
                raise RuntimeError("interrupted write")

    def delete(self, ids):
        for key in ids:
            self.rows.pop(key, None)

    def similarity_search(self, question, k):
        return [SimpleNamespace(page_content=text, metadata=meta)
                for text, meta in list(self.rows.values())[:k]]


def pages(text, name="Guide.pdf"):
    return [{"source": name, "page_number": 4, "text": text}]


class RevisionTests(TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.index = DocumentIndex(self.store, SimpleNamespace(split_text=lambda t: t.split("|")))
        self.index.replace(pages("30 days|Inspect"))

    def test_repeat_does_not_reembed(self):
        self.index.replace(pages("30 days|Inspect|Inspect"))
        self.assertEqual(self.store.embedded, ["30 days", "Inspect"])

    def test_corrected_interval_replaces_only_matching_file(self):
        self.index.replace(pages("Weekly", "Other.pdf"))
        self.index.replace(pages("60 days|Inspect"))
        hits = self.index.search("interval")
        self.assertCountEqual([d.page_content for d in hits], ["60 days", "Inspect", "Weekly"])
        self.assertEqual(self.store.embedded.count("Inspect"), 1)

    def test_legacy_ids_and_removed_text(self):
        self.store.rows["old-id"] = ("Old", {"source": "Guide.pdf", "page_number": 9})
        self.index.replace(pages("Inspect"))
        self.assertEqual([d.page_content for d in self.index.search("x")], ["Inspect"])

    def test_partial_upsert_keeps_previous_revision(self):
        before = self.store.rows.copy()
        self.store.fail = True
        with self.assertRaises(RuntimeError):
            self.index.replace(pages("60 days|New"))
        self.assertEqual(self.store.rows, before)

    def test_blank_revision_preserves_previous_text(self):
        before = self.store.rows.copy()
        with self.assertRaises(ValueError):
            self.index.replace(pages(" "))
        self.assertEqual(self.store.rows, before)


class AnswerTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.index = Mock()
        self.index.search.return_value = [
            SimpleNamespace(page_content="Inspect", metadata={"source": "A", "page_number": 4})
        ]
        self.chain = AsyncMock()
        self.chain.ainvoke.return_value = "Inspect [1]"
        self.rewrite = AsyncMock(return_value="When to inspect the pump?")
        self.history = ["pump"]

    async def ask(self):
        return await document_answer("When?", self.history, self.index, self.rewrite,
                                     lambda: self.chain)

    async def test_rewrite_only_for_search(self):
        result, sources = await self.ask()
        self.index.search.assert_called_once_with("When to inspect the pump?")
        self.assertEqual(result, "Inspect [1]")
        self.assertEqual(sources[0]["page_number"], 4)
        self.chain.ainvoke.assert_awaited_once_with({
            "question": "When?", "history": self.history, "context": "[1] A (page 4)\nInspect"
        })

    async def test_first_message_skips_rewrite(self):
        self.history = []
        await self.ask()
        self.rewrite.assert_not_called()

    async def test_unavailable_rewrite_uses_original_question(self):
        for error in (TimeoutError(), RuntimeError()):
            self.rewrite.side_effect = error
            await self.ask()
            self.index.search.assert_called_with("When?")

    async def test_disable_rewrite_and_skip_empty_generation(self):
        self.rewrite = None
        self.index.search.return_value = []
        self.assertEqual((await self.ask())[1], [])
        self.chain.ainvoke.assert_not_called()

    async def test_invalid_citation_withholds_answer_and_keeps_passages(self):
        self.chain.ainvoke.return_value = "90 days [9]"
        answer, sources = await self.ask()
        self.assertNotIn("90 days", answer)
        self.assertEqual(len(sources), 1)

    def test_citation_formats(self):
        for text in ("No citation", "Bad [0]", "Bad [1] [3]", "Bad [1,2]", "Bad [1] ["):
            self.assertIn("verify", checked_answer(text, 2))
        self.assertEqual(checked_answer("OK [1] [2]", 2), "OK [1] [2]")
        self.assertIn("enough information", checked_answer("INSUFFICIENT_EVIDENCE", 2))
