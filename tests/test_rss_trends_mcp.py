import tempfile
import unittest
from pathlib import Path

import rss_trends_mcp as m


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name

    def file(self, name, text):
        path = Path(self.folder) / name
        path.write_text(text)
        return str(path)


RSS = """<rss><channel><title>News</title>
<item><title>Python release is here</title><link>https://example.com/1</link></item>
<item><title>Why Python won</title><link>https://example.com/2</link></item>
</channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Rust news</title>
<link href="https://example.com/3"/></entry></feed>"""


class FeedTest(Base):
    def test_rss_and_atom(self):
        self.assertEqual(len(m.read_feed(self.file("a.xml", RSS))), 2)
        self.assertEqual(m.read_feed(self.file("b.xml", ATOM))[0]["link"],
                         "https://example.com/3")

    def test_trending_survives_a_bad_feed(self):
        result = m.trending_topics(self.file("a.xml", RSS) + ", /missing.xml")
        self.assertEqual([t["topic"] for t in result["topics"]], ["python"])
        self.assertIn("/missing.xml", result["errors"])

    def test_search(self):
        found = m.search_feeds(self.file("a.xml", RSS), "WHY")["items"]
        self.assertEqual([e["title"] for e in found], ["Why Python won"])

    def test_entities_are_refused(self):
        with self.assertRaises(ValueError):
            m.read_feed(self.file("c.xml", '<!DOCTYPE a [<!ENTITY b "c">]><a/>'))


class ProtocolTest(unittest.TestCase):
    def test_tools_are_listed(self):
        tools = m.handle({"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual({tool["name"] for tool in tools}, set(m.TOOLS))

    def test_bad_arguments_are_reported(self):
        for name in m.TOOLS:
            result = m.handle({"id": 1, "method": "tools/call",
                               "params": {"name": name}})["result"]
            self.assertTrue(result["isError"])


if __name__ == "__main__":
    unittest.main()
