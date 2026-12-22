from types import SimpleNamespace
from unittest import TestCase
from app.core.evidence import page_chunks, chunk_id, evidence, context

class TestEvidence(TestCase):
    def test_multiple_chunks_and_skipped_page(self):
        pages=[dict(source="Guide",page_number=1,text="a|b"),dict(source="Guide",page_number=3,text="c")]
        splitter=SimpleNamespace(split_text=lambda s:s.split("|"))
        chunks=list(page_chunks(pages,splitter))
        self.assertEqual([m["page_number"] for _,m in chunks],[1,1,3])

    def test_context_matches_return_order(self):
        def doc(p):return SimpleNamespace(metadata={"source":"Guide","page_number":p},page_content="abc")
        refs=evidence([doc(2),doc(2),doc(1)])
        self.assertEqual(context(refs),"[1] Guide (page 2)\nabc\n\n[2] Guide (page 1)\nabc")

    def test_no_placeholder_citation(self):
        self.assertEqual(evidence([SimpleNamespace(metadata={"source":"initialization"},page_content="placeholder")]),[])

    def test_chunk_id_is_stable_and_page_specific(self):
        meta=dict(source="Guide",page_number=1)
        self.assertEqual(chunk_id("a",meta),chunk_id("a",dict(meta)))
        self.assertNotEqual(chunk_id("a",meta),chunk_id("a",dict(meta,page_number=2)))
