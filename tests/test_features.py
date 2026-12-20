import json
import os
import re
import unittest
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from openai import APIStatusError

import main
from src import db
from src.agents import evaluate_items_batch, generate_deep_dive, request_json
from src.config import MAX_ATTEMPTS
from src.fetcher import fetch_page_context
from src.notifier import notify_edition
from src.ranking import score
from src.trends import trends
from src.wechat_formatter import article_from_report, convert_md_to_wechat_html
from test_pipeline import DAY, QUOTE, item, model, Offline


class Voice(unittest.TestCase):
    """文案由证据字段直接生成，不依赖文案变体池。"""

    def test_prompts_forbid_stock_phrases(self):
        from src.prompts import COMMON, AGENT_B_ANALYST_SYSTEM, AGENT_B_GRADE_RULES
        self.assertIn("不要写", COMMON)
        self.assertIn("9.9元早鸟价", AGENT_B_ANALYST_SYSTEM)
        self.assertNotIn('"approach"', AGENT_B_GRADE_RULES["C"])
        self.assertIn("禁止输出 approach", AGENT_B_GRADE_RULES["C"])

    def test_no_second_social_generator(self):
        import src.agents as agents
        self.assertFalse(hasattr(agents, "generate_social_posts"))


class Sources(unittest.TestCase):
    def test_legacy_wechat_preserves_lists_notes_and_source(self):
        report = ("# Daily\n\n### 项目/动态名称：项目一\n- **核心定位**：示例\n"
                  "- **技术架构亮点**：\n  1. 第一项\n  - 补充\n"
                  "- **原址链接**：https://example.org/demo\n\n> 资料受限\n\n---\n")
        body = convert_md_to_wechat_html(article_from_report(report))
        self.assertIn("第一项</li>", body)
        self.assertIn("补充</li>", body)
        self.assertIn("资料受限", body)
        self.assertIn('href="https://example.org/demo"', body)

    def test_versioned_evidence(self):
        for url, html, code, grade in [
            ("https://github.com/org/name", '<article class="markdown-body">' + QUOTE * 10 + "</article>", 200, "A"),
            ("https://example.com", "<main>" + QUOTE * 8 + "</main>", 200, "B"),
            ("https://example.com", "Just a moment " + QUOTE * 10, 200, "C"),
            ("https://example.com", QUOTE * 10, 403, "C"),
        ]:
            response = httpx.Response(code, text=html, request=httpx.Request("GET", url))
            with patch.object(httpx.Client, "get", return_value=response):
                self.assertEqual(fetch_page_context(dict(item(), url=url))[0], grade)

    def test_weights(self):
        evaluation = dict(business=10, innovation=8, feasibility=6, reach=4, demand=2)
        self.assertEqual(score(evaluation, "A"), 7.1)
        self.assertEqual(score(evaluation, "C"), 6.6)

    def test_validation(self):
        evaluation = model("", [item()], 0)["results"][0]
        with patch("src.agents.request_json", return_value={"results": [
                dict(evaluation, business=12), dict(evaluation, id="mystery"),
                dict(evaluation, worth="false")]}):
            self.assertEqual(evaluate_items_batch([item()]), {})
        analysis = model("", dict(grade="A"), 0)
        with patch("src.agents.request_json", return_value=dict(analysis, summary="只需99美元")):
            with self.assertRaises(ValueError):
                generate_deep_dive(item(), "A", QUOTE)
        with patch("src.agents.request_json", return_value=dict(analysis, difficulty="很高")):
            with self.assertRaises(ValueError):
                generate_deep_dive(item(), "A", QUOTE)

    def test_analysis_fields_follow_evidence_tier(self):
        for grade in ("B", "C"):
            payload = model("", dict(grade=grade), 0)
            with patch("src.agents.request_json", return_value=payload):
                result = generate_deep_dive(item(), grade, QUOTE)
            self.assertNotIn("approach", result)
            self.assertNotIn("experiment", result)
            self.assertNotIn("difficulty", result)
            self.assertIn("headline", result)
        with patch("src.agents.request_json", return_value=dict(
                model("", dict(grade="C"), 0), experiment="做一个落地页预售")):
            with self.assertRaises(ValueError):
                generate_deep_dive(item(), "C", QUOTE)

    def test_transient_retries_only(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "offline", "LLM_MODEL": "test"}, clear=True), \
                patch("src.agents.OpenAI") as client, patch("src.agents.time.sleep") as sleep:
            create = client.return_value.__enter__.return_value.chat.completions.create
            for status, attempts in [(401, 1), (429, 3), (503, 3)]:
                create.reset_mock()
                response = httpx.Response(status, request=httpx.Request("POST", "https://example.org"))
                create.side_effect = APIStatusError("unavailable", response=response, body=None)
                with self.assertRaises(APIStatusError):
                    request_json("", {}, 0.2)
                self.assertEqual(create.call_count, attempts)
            self.assertEqual(sleep.call_count, 4)

    def test_empty_or_invalid_json_retries_then_recovers_or_raises(self):
        def response(content):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                usage=SimpleNamespace(total_tokens=1),
            )

        with patch.dict(os.environ, {"LLM_API_KEY": "offline", "LLM_MODEL": "test"}, clear=True), \
                patch("src.agents.OpenAI") as client, patch("src.agents.time.sleep") as sleep:
            create = client.return_value.__enter__.return_value.chat.completions.create
            # 一次空响应后恢复：应重试成功
            create.side_effect = [response(""), response('{"ok": true}')]
            self.assertEqual(request_json("", {}, 0.2), {"ok": True})
            self.assertEqual(create.call_count, 2)
            # 持续返回空响应：应重试 3 次后抛出错误
            sleep.reset_mock()
            create.reset_mock()
            create.side_effect = lambda *a, **k: response("not json")
            with self.assertRaises(json.JSONDecodeError):
                request_json("", {}, 0.2)
            self.assertEqual(create.call_count, 3)
            self.assertEqual(sleep.call_count, 2)

    def test_deltas_require_exact_dates(self):
        base = dict(item(), day=DAY, stars=100, title="Ask HN: Agent workflow?")
        rows = [base, dict(base, day="2026-12-18", stars=91), dict(base, day="2026-11-19", stars=80),
                dict(base, day="2026-12-13", source="Hacker News", stars=None)]
        result = trends(rows, DAY)
        self.assertEqual(result["growth"][0]["changes"], {"1": 9, "30": 20})
        self.assertEqual(result["topics"]["Agent"], 1)
        self.assertEqual(len(result["multi"]), 1)
        self.assertEqual(len(result["demands"]), 1)


class Publishing(Offline):

    def test_existing_legacy_edition_can_notify_once_without_regeneration(self):
        os.environ["GITHUB_OUTPUT"] = "step.txt"
        step = Path("step.txt")
        social = Path("output/social")
        social.mkdir(parents=True)
        Path(f"output/{DAY}.md").write_text("# Daily", encoding="utf-8")
        (social / f"{DAY}_wechat.md").write_text(
            "### 备选标题\n- 标题一\n- 标题二\n\n---\n\n- 正文", encoding="utf-8")
        (social / f"{DAY}_wechat.html").write_text("<article>Daily</article>")
        (social / f"{DAY}_x_thread.md").write_text("X draft")
        main.run(DAY)
        self.assertEqual(step.read_text().strip(), "edition=" + DAY)
        with patch("src.notifier.send_feishu_notify", return_value=True) as send:
            notify_edition(DAY)
            send.assert_called_once_with(DAY, ["标题一", "标题二"], "X draft")
        step.write_text("")
        main.run(DAY)
        self.assertEqual(step.read_text(), "")
        self.fetch.assert_not_called()
        self.model.assert_not_called()

    def test_missing_webhook_does_not_consume_notification(self):
        os.environ["GITHUB_OUTPUT"] = "step.txt"
        main.run(DAY)
        notify_edition(DAY)
        step = Path("step.txt")
        step.write_text("")
        main.run(DAY)
        self.assertEqual(step.read_text().strip(), "edition=" + DAY)

    def test_revisit_does_not_count_as_a_second_mention(self):
        repo = dict(item(), id="gh_x/y", url="https://github.com/x/y", score=9,
                    source="GitHub Trending", stars=100)
        with closing(db.connect()) as conn:
            db.ingest(conn, [repo], DAY)
            db.published(conn, [repo], DAY)
            self.assertEqual(db.revisit(conn, "2026-12-20"), [repo["url"]])
            self.assertEqual(db.revisit(conn, "2026-12-21"), [])
            db.ingest(conn, [dict(repo, source="Star 回访", stars=108)], "2026-12-20")
            stats = trends(db.history(conn, "2026-12-20"), "2026-12-20")
            self.assertEqual(stats["growth"][0]["changes"], {"1": 8})
            self.assertEqual(stats["multi"], [])

    def test_retry_notification_after_unsuccessful_deploy(self):
        os.environ["GITHUB_OUTPUT"] = "step.txt"
        step = Path("step.txt")
        main.run(DAY)
        step.write_text("")
        main.run(DAY)
        self.assertEqual(step.read_text().strip(), "edition=" + DAY)
        with patch("src.notifier.send_feishu_notify") as send:
            notify_edition(DAY)
            send.assert_called_once()
        step.write_text("")
        main.run(DAY)
        self.assertEqual(step.read_text(), "")

    def test_old_reports_search_and_link(self):
        Path("output").mkdir()
        md = "# Daily\n\n### 项目/动态名称：First\n" + "内容" * 700
        md += "\n\n### 项目/动态名称：Nekt\n\n- **原址链接**：https://example.org/nekt"
        Path("output/2026-12-19.md").write_text(md, encoding="utf-8")
        main.run(DAY)
        self.fetch.assert_not_called()
        page = Path("index.html").read_text(encoding="utf-8")
        data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page)[1])
        self.assertIn("Nekt", data["issues"][0]["cards"][1]["search"])
        description = ET.parse("feed.xml").findtext("channel/item/description")
        self.assertIn('href="https://example.org/nekt"', description)

    def test_all_model_errors_persist(self):
        with patch("src.ranking.generate_deep_dive", side_effect=RuntimeError("simulated")):
            with self.assertRaises(RuntimeError):
                main.run(DAY)
        self.assertFalse(Path("output/2026-12-19.md").exists())
        self.fetch.return_value = []
        self.assertTrue(main.run(DAY))

    def test_independent_source_and_interests(self):
        os.environ["RADAR_INTERESTS"] = "Agent 7"
        self.fetch.return_value = [item(i) for i in range(1, 8)] + [item(8, "Hacker News")]
        main.run(DAY)
        cards = json.loads(Path("output/cards/2026-12-19.json").read_text(encoding="utf-8"))["cards"]
        self.assertEqual(cards[0]["title"], "Agent 7")
        self.assertEqual(cards[1]["source"], "Hacker News")

    def test_history_deduplicates_urls_across_sources(self):
        with closing(db.connect()) as conn:
            db.ingest(conn, [item(), dict(item(), source="Hacker News", id="hn_1")], DAY)
            self.assertEqual(len(list(db.candidates(conn, ["new"]))), 1)
            self.assertEqual(len(db.history(conn, DAY)), 2)

    def test_rejected_expires_and_releases_url(self):
        stale = dict(item(), id="stale", added="2020-01-01")
        with closing(db.connect()) as conn:
            conn.execute("INSERT INTO queue(id,item,state,added) VALUES(?,?,'rejected',?)",
                         (stale["id"], json.dumps(stale, ensure_ascii=False), stale["added"]))
            # 过期 rejected 被清理,且其 URL 不再占用,新条目可入队。
            fresh = dict(item(), source="Hacker News", id="fresh")
            db.ingest(conn, [fresh], DAY)
            rows = list(conn.execute("SELECT id,state FROM queue"))
            self.assertEqual([(r["id"], r["state"]) for r in rows], [("fresh", "new")])

    def test_retry_reaches_terminal_state(self):
        with closing(db.connect()) as conn:
            db.ingest(conn, [item()], DAY)
            target = list(db.candidates(conn, ["new"]))[0]
            for _ in range(MAX_ATTEMPTS - 1):
                db.retry(conn, target["id"])
                self.assertEqual(len(list(db.candidates(conn, ["retry"]))), 1)
            # 达到上限后转入终态,不再进入 retry 队列。
            db.retry(conn, target["id"])
            self.assertEqual(list(db.candidates(conn, ["retry"])), [])
            state = conn.execute("SELECT state,attempts FROM queue WHERE id=?", (target["id"],)).fetchone()
            self.assertEqual((state["state"], state["attempts"]), ("rejected", MAX_ATTEMPTS))
