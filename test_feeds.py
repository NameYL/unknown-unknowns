"""Offline contract and failure-mode tests. No external requests or personal data."""
import datetime as dt
import os
import socket
import tempfile
import unittest
from unittest.mock import patch

import feeds

NOW = dt.datetime(2026, 12, 29, 15, tzinfo=dt.timezone.utc)
DAY = NOW.date()


class TestFeeds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"UU_DATA": tmp.name, "UU_CRATES_CONTACT": "", "UU_WIKIMEDIA_CONTACT": ""})
        env.start()
        self.addCleanup(env.stop)
        # Any unmocked request is a failing test.
        network = patch("feeds.http.client.HTTPSConnection", side_effect=AssertionError("unexpected network"))
        network.start()
        self.addCleanup(network.stop)

    def test_registry_and_switches(self):
        self.assertEqual(len(feeds._BY_ID), len(feeds.SOURCES))
        defaults = {s["id"] for s in feeds.SOURCES if s["enabled"]}
        self.assertTrue({"github", "hn", "hn_branches", "arxiv", "openalex", "openstax"} <= defaults)
        for s in feeds.SOURCES:
            self.assertTrue(feeds._link(s["url"]))
            self.assertIn(s["kind"], {"project", "paper", "explore", "news", "foundation", "counter"})
            self.assertEqual([], feeds.collect({**s, "enabled": False}))

    def test_network_whitelist(self):
        for url in ["file:///tmp/feed", "http://github.com/feed", "https://user@github.com/",
                    "https://127.0.0.1/", "https://github.com:8080/feed", "https://github.com.bad.test",
                    "https://[::1]/", "https://github.com/\r\n"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                feeds._request(url, {})
        local = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.1", 443))]
        with patch.object(socket, "getaddrinfo", return_value=local), self.assertRaises(ValueError):
            feeds._public_socket(("github.com", 443), 3)

    def test_http_cache_etag_and_retries(self):
        url = "https://github.com/openai/codex/releases.atom"
        replies = [(503, {}, b""), (200, {"ETag": "sample"}, b"ok"), (304, {}, b"")]
        with patch("feeds._request", side_effect=replies) as req, patch("feeds.time.sleep"):
            self.assertEqual(feeds._fetch(url), b"ok")
            self.assertEqual(feeds._fetch(url), b"ok")
            self.assertEqual(req.call_count, 2)
            self.assertEqual(feeds._fetch(url, ttl=0), b"ok")
            self.assertEqual(req.call_args.args[1]["If-None-Match"], "sample")

    def test_no_redirect_or_rate_limit_retry(self):
        for code in (302, 403, 429):
            with patch("feeds._request", return_value=(code, {}, b"")) as req:
                with self.assertRaises(RuntimeError):
                    feeds._fetch("https://github.com/feed")
                req.assert_called_once()

    def test_contact_opt_in_is_per_host(self):
        with self.assertRaises(ValueError):
            feeds.collect({"id": "wiki", "enabled": True})
        with self.assertRaises(ValueError):
            feeds.collect({"id": "crates", "enabled": True})
        with patch.dict(os.environ, {"UU_CRATES_CONTACT": "https://example.org/bot"}), \
                patch("feeds._request", return_value=(200, {}, b'{"crates":[]}')) as req:
            self.assertEqual([], feeds.collect({"id": "crates", "enabled": True}))
            self.assertIn("https://example.org/bot", req.call_args.args[1]["User-Agent"])
            feeds._fetch("https://github.com/test")
            self.assertNotIn("example.org", req.call_args.args[1]["User-Agent"])

    def test_custom_rss_incremental(self):
        feed = b"""<rss version="2.0"><channel>
        <item><title>Old</title><link>https://github.com/old</link><pubDate>2023-01-03</pubDate></item>
        <item><title>New</title><link>/new</link><pubDate>Tue, 29 Dec 2026 10:00:00 +0800</pubDate>
        <description><![CDATA[<b>Read</b> &amp; evaluate]]></description></item>
        <item><title>Not a link</title><link>javascript:bad</link></item>
        </channel></rss>"""
        s = dict(id="custom", name="My Feed", url="https://github.com/test.atom", type="rss", kind="news")
        with patch("feeds._fetch", return_value=feed):
            result = feeds.collect(s, NOW)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["note"], "Read & evaluate")
        self.assertEqual(result[0]["url"], "https://github.com/new")
        self.assertEqual(result[0]["published"], "2026-12-29T02:00:00+00:00")

    def test_atom_and_xml_defenses(self):
        atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
            <title>Title</title><link href="https://x.test/self" rel="self"/>
            <link href="http://arxiv.org/abs/0000.0000v1" rel="alternate"/>
            <published>2026-01-01T13:25:01Z</published><summary>Abstract</summary></entry></feed>"""
        with patch("feeds._fetch", return_value=atom):
            row, = feeds.collect({"id": "arxiv"})
            self.assertEqual(row["url"], "https://arxiv.org/abs/0000.0000v1")
            self.assertEqual(row["kind"], "paper")
        for bad in [b"<!DOCTYPE rss><rss/>", b"<!ENTITY whatever><rss/>", b"<html/>"]:
            with patch("feeds._fetch", return_value=bad), self.assertRaises(ValueError):
                feeds.collect({"id": "lobsters"})

    def test_hn_overlap_and_low_votes(self):
        story = {"objectID": "8", "title": "Show HN: Demo", "points": 1, "url": "https://example.org/"}
        with patch("feeds._json", return_value={"hits": [story, dict(story, title="Other")]}) as query:
            row, = feeds._hn(feeds._BY_ID["hn"], NOW, NOW - dt.timedelta(hours=2))
        self.assertIn("低票", row["signal"])
        self.assertEqual(row["metric"], 1)
        ts = int((NOW - dt.timedelta(hours=4)).timestamp())
        self.assertEqual(query.call_args.kwargs["numericFilters"], f"created_at_i>={ts}")

    def test_hn_branch_skip_replies_and_self(self):
        post = dict(objectID="42", title="Tool", author="a", url="https://github.com/org/tool", num_comments=5)
        comment = dict(parent_id=42, objectID="43", author="b",
                       comment_text='I built <a href="https:&#x2F;&#x2F;github.com/other/demo">it</a>. '
                                    '<a href="https://github.com/org/tool/README.md">same project</a>')
        nested = dict(comment, parent_id=43, comment_text='I built <a href="https://example.org/">it</a>')
        with patch("feeds._json", side_effect=[{"hits": [post]}, {"hits": [comment, nested]}]):
            row, = feeds.collect({"id": "hn_branches"})
        self.assertIn("自述", row["signal"])
        self.assertEqual(row["url"], "https://github.com/other/demo")
        self.assertTrue(row["via"].endswith("43"))
        self.assertTrue(row["extra"].endswith("42"))

    def test_github_licensing_and_incomplete_page(self):
        repo = dict(full_name="org/project", description="Project", language="C", size=25,
                    html_url="https://github.com/org/project", created_at=DAY.isoformat(), stargazers_count=42)
        data = {"items": [repo, dict(repo, license={"spdx_id": "MIT"})]}
        with patch("feeds._json", return_value=data):
            unknown, mit = feeds.collect({"id": "github"})
            self.assertIn("许可待查", unknown["signal"])
            self.assertEqual("MIT", mit["license"])
            self.assertEqual(42, mit["metric"])
        with patch("feeds._json", return_value={"incomplete_results": True}), self.assertRaises(RuntimeError):
            feeds.collect({"id": "github"})

    def test_hf_empty_day_and_publication_vs_submission(self):
        p = dict(id="0000.1111", title="Example", publishedAt="2025-04-12", githubRepo="https://github.com/a/b")
        with patch("feeds._json", side_effect=[[], [{"paper": p}]]) as query:
            row, = feeds._hf(feeds._BY_ID["hf"], DAY)
        self.assertEqual(query.call_args.kwargs["date"], "2026-12-28")
        self.assertEqual(row["published"], "2025-04-12")
        self.assertEqual(row["extra"], p["githubRepo"])

    def test_readme_budget_and_fallback(self):
        repos = [dict(full_name=f"org/p{i}", language="Rust", size=100, description=None,
                      html_url=f"https://github.com/org/p{i}", created_at="2026-12-28", stargazers_count=i)
                 for i in range(3)]
        with patch("feeds._json", return_value={"items": repos}), patch("feeds._fetch", side_effect=[
                b"## README\nA small tool.\n```sh\ncommand\n```", RuntimeError("404")]) as fetch:
            a, b, c = feeds.collect({"id": "github"})
        self.assertEqual(fetch.call_count, 2)
        self.assertIn("small tool", a["note"])
        self.assertNotIn("command", a["note"])
        self.assertTrue(a["via"].startswith("https://raw.githubusercontent.com/"))
        self.assertTrue("未提供" in b["note"] and "未提供" in c["note"])

    def test_extra_discipline_accepts_only_ids(self):
        path = feeds.Path(os.environ["UU_DATA"]) / "disciplines.json"
        path.write_text('[{"label":"教育","level":"subfield","id":3304}]', encoding="utf-8")
        self.assertIn(("教育", "subfield", "3304"), feeds._disciplines())
        path.write_text('[{"label":"教育","level":"search","id":"text"}]', encoding="utf-8")
        with self.assertRaises(ValueError):
            feeds._disciplines()

    def test_openalex_no_future_and_reconstruct_abstract(self):
        work = dict(id="https://openalex.org/W000", title="Study", publication_date="2026-12-20",
                    abstract_inverted_index={"second": [1], "first": [0], "body": list(range(2, 45))})
        result = {"results": [work, dict(work, publication_date="2028-01-02")]}
        with patch("feeds._json", return_value=result) as query:
            row, = feeds._openalex(feeds._BY_ID["openalex"], DAY)
            self.assertTrue(row["note"].startswith("first second body"))
            self.assertEqual(query.call_args.kwargs["seed"], 20261229)
            self.assertEqual([], list(feeds._openalex(feeds._BY_ID["classics"], DAY)))
        self.assertGreaterEqual(len(set(d[0] for d in feeds.DISCIPLINES)), 19)

    def test_foundation_and_real_dependency_intersection(self):
        data = [dict(name="a", version="1", dependencies={"both": "^1", "one": "^2"}),
                dict(name="b", version="2", dependencies={"both": "^2"}, devDependencies={"one": "^2"})]
        with patch("feeds._json", side_effect=data):
            row, = feeds.collect({"id": "npm"})
        self.assertEqual(row["title"], "both")
        self.assertEqual("", row["published"])
        courses = b"""Courses | Duration | Effort | Notes | Prerequisites | Discussion
[Systems](coursepages/sys.md)| 3 weeks | 1h | none | [C](https://example.org/) | chat"""
        with patch("feeds._fetch", return_value=courses):
            row, = feeds.collect({"id": "ossu", "enabled": True})
        self.assertTrue(row["note"].endswith(" C"))

    def test_wiki_identifiers_and_revision(self):
        data = {"query": {"pages": [{"title": "Compiler", "extract": "Example", "lastrevid": 28,
                 "pageprops": {"wikibase_item": "Q47506"}, "fullurl": "https://en.wikipedia.org/wiki/Compiler"}]}}
        with patch("feeds._json", return_value=data):
            row, = feeds.collect({"id": "wiki", "enabled": True})
        self.assertTrue(row["extra"].endswith("Q47506"))
        self.assertTrue(row["via"].endswith("oldid=28"))
