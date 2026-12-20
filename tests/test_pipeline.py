import os
import tempfile
import unittest
from contextlib import chdir, closing
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

import main
from src import db
from src.agents import get_candidate_models
from src.config import OUTPUT
from src.reports import read_json

DAY = "2026-12-19"
QUOTE = "Original product information."


def item(i=1, source="Product Hunt"):
    url = f"https://www.producthunt.com/products/item-{i}"
    return dict(id=db.product_id(url), title=f"Agent {i}", url=url, description=QUOTE, source=source)


def model(prompt, payload, temperature):
    if isinstance(payload, dict) and "grade" in payload:
        grade = payload["grade"]
        result = dict(quote=QUOTE, summary="一条 agent 产品线索", headline="Agent 线索待核实",
                      angle="这条简介没有说明适用范围，先核对什么？")
        if grade == "A":
            result.update(approach="按 README 的结构复现", need="可能需要自动化场景（推断）",
                          experiment="核对近期提交与开放问题", difficulty="低")
        elif grade == "B":
            result["observation"] = "网页说明了一个具体用法"
        return result
    return {"results": [dict(id=i["id"], business=9, innovation=9, feasibility=9, reach=9, demand=9,
                             category="开发工具", topic="Agent", reason="测试", worth=True) for i in payload]}


class Offline(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(prefix=".radar-test-", dir=Path.cwd()))
        self.enterContext(chdir(temp))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.fetch = self.enterContext(patch("main.fetch_all_sources", return_value=[item()]))
        self.context = self.enterContext(patch("src.ranking.fetch_page_context", return_value=("C", QUOTE)))
        self.model = self.enterContext(patch("src.agents.request_json", side_effect=model))


class Pipeline(Offline):
    def test_no_empty_edition_retry_then_no_duplicate(self):
        self.fetch.return_value = [item(i) for i in range(6)]
        self.context.return_value = ("D", "")
        self.assertFalse(main.run(DAY))
        self.assertFalse((OUTPUT / f"{DAY}.md").exists())
        self.context.return_value = ("C", QUOTE)
        self.fetch.return_value = []
        self.assertTrue(main.run(DAY))
        self.assertEqual(len(read_json(OUTPUT / "cards" / f"{DAY}.json")["cards"]), 5)
        self.model.reset_mock()
        self.assertFalse(main.run(DAY))
        self.model.assert_not_called()
        self.assertTrue(main.run("2026-12-20"))
        self.assertEqual(len(read_json(OUTPUT / "cards/2026-12-20.json")["cards"]), 1)
        self.assertTrue((OUTPUT / "weekly/2026-12-20.md").exists())

    def test_old_numeric_ids_survive(self):
        with closing(db.connect()) as conn:
            db.published(conn, [dict(item(), id="ph_1234", score=9)], DAY)
            db.ingest(conn, [dict(item(), url=item()["url"] + "/?ref=feed")], DAY)
            self.assertEqual(list(db.candidates(conn, ["new"])), [])
            self.assertEqual(db.product_id(item()["url"] + "/?x=1"), item()["id"])

    def test_c_generates_labeled_copy(self):
        main.run(DAY)
        for suffix in ["wechat.md", "x_thread.md", "xiaohongshu.md", "jike.md"]:
            text = (OUTPUT / "social" / f"{DAY}_{suffix}").read_text(encoding="utf-8")
            self.assertIn("仅有简介", text)
            self.assertNotIn("未核实实现", text)
        report = (OUTPUT / f"{DAY}.md").read_text(encoding="utf-8")
        self.assertIn("原文摘录", report)
        self.assertNotIn("验证动作", report)
        card = read_json(OUTPUT / "cards" / f"{DAY}.json")["cards"][0]
        for invented in ("approach", "need", "experiment", "difficulty", "observation"):
            self.assertNotIn(invented, card)

    def test_no_second_pass_generation(self):
        main.run(DAY)
        # 一次评分 + 一次证据分析；标题与分发稿不再交给第二个模型调用。
        self.assertEqual(self.model.call_count, 2)

    def test_real_signals_reach_the_report(self):
        self.fetch.return_value = [dict(item(), signals={"stars": 42, "open_issues": 3, "commits_7d": 1})]
        main.run(DAY)
        report = (OUTPUT / f"{DAY}.md").read_text(encoding="utf-8")
        self.assertIn("来源信号", report)
        self.assertIn("Star 42", report)
        self.assertIn("开放 issue/PR 3", report)
        card = read_json(OUTPUT / "cards" / f"{DAY}.json")["cards"][0]
        self.assertEqual(card["signals"]["commits_7d"], 1)

    def test_wechat_preserves_daily_fields_and_full_urls_inside_copy_area(self):
        self.fetch.return_value = [item(1), item(2)]
        self.context.return_value = ("A", QUOTE * 6)
        main.run(DAY)
        md = (OUTPUT / "social" / f"{DAY}_wechat.md").read_text(encoding="utf-8")
        html = (OUTPUT / "social" / f"{DAY}_wechat.html").read_text(encoding="utf-8")
        body = BeautifulSoup(html, "html.parser").select_one("#wechat-article-body")
        self.assertEqual(len(body.select("h3")), 2)
        for name in ["定位摘要", "原文摘录", "工程线索（据原文）", "需求线索", "验证动作", "预计难度", "原址链接"]:
            self.assertEqual(md.count(f"**{name}**"), 2)
            self.assertEqual(len(body.find_all("strong", string=name)), 2)
        self.assertEqual([(a["href"], a.get_text()) for a in body.select("a")],
                         [(row["url"], row["url"]) for row in self.fetch.return_value])
        self.assertNotIn("备选标题", body.get_text())

    def test_invented_quote_triggers_backup(self):
        self.fetch.return_value = [item(1), item(2)]
        self.context.side_effect = [("A", "unrelated source"), ("B", QUOTE)]
        main.run(DAY)
        cards = read_json(OUTPUT / "cards" / f"{DAY}.json")["cards"]
        self.assertEqual([c["grade"] for c in cards], ["B"])

    def test_editorial_failure_resume(self):
        with patch("main.build_editorial", side_effect=ValueError):
            with self.assertRaises(ValueError):
                main.run(DAY)
        # 失败版次不得重建对外产物,保留上次站点,不发布半成品。
        self.assertFalse(Path("feed.xml").exists())
        self.assertFalse(Path("index.html").exists())
        self.fetch.reset_mock()
        self.assertTrue(main.run(DAY))
        self.fetch.assert_not_called()
        self.assertTrue(Path("feed.xml").exists())

    def test_corrupt_history_json_is_skipped(self):
        cards_dir = OUTPUT / "cards"
        cards_dir.mkdir(parents=True, exist_ok=True)
        (cards_dir / "2026-12-18.json").write_text("{broken json", encoding="utf-8")
        self.assertTrue(main.run(DAY))
        self.assertTrue((OUTPUT / f"{DAY}.md").exists())

    def test_corrupt_trends_json_does_not_crash_weekly(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / "trends.json").write_text("{broken json", encoding="utf-8")
        main.build("2026-12-20", force_weekly=True)

    def test_no_cross_provider_fallback(self):
        os.environ["LLM_MODEL"] = "deepseek-chat"
        self.assertEqual(get_candidate_models(), ["deepseek-chat"])
