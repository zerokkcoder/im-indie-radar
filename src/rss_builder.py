import glob
import os
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
import xml.etree.ElementTree as ET
from src.config import site_url as public_url
from src.render import render_md

def build_rss_feed(limit: int = 20):
    """扫描最近 N 期简报生成标准 RSS 2.0 订阅源 feed.xml"""
    md_files = sorted(glob.glob(os.path.join("output", "20*.md")), reverse=True)[:limit]
    if not md_files:
        print("ℹ️ 暂无简报文件，跳过 feed.xml 生成。")
        return

    site_url = public_url()
    feed_url = f"{site_url}/feed.xml"

    rss = ET.Element("rss", version="2.0", attrib={"xmlns:atom": "http://www.w3.org/2005/Atom"})
    channel = ET.SubElement(rss, "channel")

    ET.SubElement(channel, "title").text = "🛰️ AI 开源与海外独立开发情报雷达"
    ET.SubElement(channel, "link").text = site_url
    ET.SubElement(channel, "description").text = "每日自动扫描 GitHub Trending、Hacker News 与 Product Hunt，提炼零显卡、低成本可落地的工程与商业拆解。"
    ET.SubElement(channel, "language").text = "zh-cn"
    ET.SubElement(channel, "atom:link", href=feed_url, rel="self", type="application/rss+xml")

    tz_bj = timezone(timedelta(hours=8))

    for path in md_files:
        date_str = os.path.basename(path).replace(".md", "")
        with open(path, "r", encoding="utf-8") as f:
            raw_md = f.read()

        html_content = render_md(raw_md, strip_heading=True)

        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"📡 {date_str} AI 开源与独立开发精选拆解"
        item_link = f"{site_url}/?date={date_str}"
        ET.SubElement(item, "link").text = item_link
        ET.SubElement(item, "guid", isPermaLink="false").text = f"im-indie-radar-{date_str}"
        ET.SubElement(item, "description").text = html_content

        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=8, minute=0, tzinfo=tz_bj)
            ET.SubElement(item, "pubDate").text = format_datetime(dt)
        except ValueError:
            pass

    ET.indent(rss, space="  ")
    tree = ET.ElementTree(rss)
    tree.write("feed.xml", encoding="utf-8", xml_declaration=True)
    print(f"📡 RSS 订阅源 feed.xml 已更新（收录最近 {len(md_files)} 期）！")
