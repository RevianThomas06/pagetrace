from pathlib import Path
from threading import Thread
import json
import unittest
import urllib.error
import urllib.request

from server import Document, InputError, ROOT, ThreadingHTTPServer, Workspace, extract_pdf, make_handler, search


class RetrievalTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()

    def test_selected_passage_retains_original_page(self):
        result = search(self.ws.snapshot(), "How often should I inspect the weather mast?")
        self.assertEqual(result[0]["page"], 2)
        self.assertIn("every 14 days", result[0]["excerpt"])

    def test_report_source(self):
        result = search(self.ws.snapshot(), "What belongs in an inspection report?")
        self.assertEqual(result[0]["page"], 3)
        self.assertIn("serial number", result[0]["excerpt"])

    def test_blank_page_not_renumbered(self):
        doc = Document("doc", "test.pdf", ("", "A kayak needs inspection."))
        self.assertEqual(search([doc], "kayak")[0]["page"], 2)

    def test_unknown_terms(self):
        self.assertEqual(search(self.ws.snapshot(), "volcano"), [])

    def test_document_scope(self):
        doc = next(d for d in self.ws.snapshot() if "Night" in d.title)
        self.assertEqual(search(self.ws.snapshot(), "mast", doc.id), [])

    def test_bad_upload(self):
        with self.assertRaisesRegex(InputError, "valid"):
            extract_pdf("spoof.pdf",b"<html>not pdf")

    def test_malformed_pdf(self):
        with self.assertRaisesRegex(InputError, "couldn"):
            extract_pdf("broken.pdf",b"%PDF-1.3\nnot really")


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.http = ThreadingHTTPServer(("127.0.0.1",0),make_handler(Workspace()))
        self.thread = Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()

    def hit(self,path,body=None,headers=None):
        with urllib.request.urlopen(urllib.request.Request(self.base+path, data=body, headers=headers or {}),timeout=3) as r:
            return r.status,r.read()

    def test_home_and_source_workflow(self):
        self.assertIn(b"PageTrace",self.hit("/")[1])
        _, raw = self.hit("/api/search",b'{"question":"weather mast"}',{"Content-Type":"application/json"})
        found = json.loads(raw)["sources"][0]
        _, source = self.hit(found["source"])
        self.assertEqual(json.loads(source)["page"], 2)
        self.assertIn(b"14 days",source)

    def test_upload_round_trip(self):
        demo = (ROOT/"demo"/"Aster Field Handbook.pdf").read_bytes()
        code,raw = self.hit("/api/documents",demo,{"Content-Type":"application/pdf","X-Filename":"New%20copy.pdf"})
        self.assertEqual(code,201)
        self.assertEqual(json.loads(raw)["title"],"New copy.pdf")
        payload = json.dumps({"question":"weather mast","document":json.loads(raw)["id"]}).encode()
        _, answer = self.hit("/api/search",payload)
        self.assertEqual(json.loads(answer)["sources"][0]["document"],"New copy.pdf")

    def test_rejects_invalid_json(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.hit("/api/search",b'{"question":false}')
        self.assertEqual(ctx.exception.code,400)


if __name__ == "__main__":
    unittest.main()
