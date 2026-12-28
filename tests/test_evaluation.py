import unittest
from app.core.evaluation import score_retrieval, macro_average
from app.core.lexical import BM25, Passage, tokenize


class EvaluationTests(unittest.TestCase):
    def test_perfect_rank(self):
        s = score_retrieval(["a", "b"], ["a", "b"], 2)
        self.assertEqual((s.recall, s.precision, s.ndcg, s.reciprocal_rank), (1, 1, 1, 1))

    def test_duplicate_does_not_inflate(self):
        s = score_retrieval(["a", "a", "c"], ["a", "b"], 3)
        self.assertEqual(s.recall, 0.5)
        self.assertAlmostEqual(s.precision, 1 / 3)
        self.assertLess(s.ndcg, 1)

    def test_cutoff_and_first_relevant_rank(self):
        s = score_retrieval(["x", "b", "a"], ["a", "b"], 2)
        self.assertEqual(s.reciprocal_rank, 0.5)
        self.assertEqual(s.recall, 0.5)

    def test_empty_result(self):
        s = score_retrieval([], ["a"])
        self.assertEqual((s.recall, s.ndcg, s.precision, s.reciprocal_rank), (0, 0, 0, 0))

    def test_invalid_inputs(self):
        for k in (0, -1, True, 1.2):
            with self.assertRaises(ValueError):
                score_retrieval(["a"], ["a"], k)
        with self.assertRaises(ValueError):
            score_retrieval([], [])
        with self.assertRaises(ValueError):
            macro_average([])

    def test_macro_average(self):
        a = score_retrieval(["a"], ["a"], 1)
        b = score_retrieval([], ["a"], 1)
        mean = macro_average([a, b])
        self.assertEqual((mean.recall, mean.ndcg, mean.precision, mean.reciprocal_rank), (0.5,) * 4)


class LexicalTests(unittest.TestCase):
    def setUp(self):
        self.index = BM25([
            Passage("a", "The turbine needs maintenance every month."),
            Passage("b", "The turbine maintenance log records maintenance."),
            Passage("c", "French inspection: vérifier les données."),
        ])

    def test_relevant_rank(self):
        self.assertEqual(self.index.search("maintenance log")[0].evidence_id, "b")

    def test_no_match(self):
        self.assertEqual(self.index.search("zebra"), [])

    def test_unicode_normalization(self):
        self.assertEqual(tokenize("DONNÉES"), ["données"])
        self.assertEqual(self.index.search("vérifier les données")[0].evidence_id, "c")

    def test_stable_tie(self):
        index = BM25([Passage("z", "same"), Passage("a", "same")])
        self.assertEqual([p.evidence_id for p in index.search("same")], ["a", "z"])

    def test_empty_corpus_and_document(self):
        self.assertEqual(BM25([]).search("x"), [])
        self.assertEqual(BM25([Passage("x", "")]).search("x"), [])

    def test_reject_duplicate_ids_and_invalid_limit(self):
        with self.assertRaises(ValueError):
            BM25([Passage("a", "one"), Passage("a", "two")])
        with self.assertRaises(ValueError):
            self.index.search("log", 0)


if __name__ == "__main__":
    unittest.main()
