import html
import re
from src.render import render_md


def _list_kind(line: str) -> str | None:
    if line.startswith("- "):
        return "bullet"
    if re.match(r"^\d+\. ", line):
        return "number"
    return None


def article_from_report(report: str) -> str:
    """Keep each daily field, including sourcing notes, inside the copyable article."""
    projects = report.partition("\n## 产品机会与选题")[0]
    parts = re.split(r"(?m)^### 项目/动态名称[：:]\s*", projects)[1:]
    if not parts:
        raise ValueError("简报没有项目段落，保留已有公众号稿")
    sections: list[str] = []
    for number, part in enumerate(parts, 1):
        title, _, fields = part.partition("\n")
        lines = [f"### {number:02d} · {title.strip()}"]
        for line in fields.strip().removesuffix("---").splitlines():
            field = re.match(r"^- \*\*(.+?)\*\*[：:]?(.*)$", line)
            if field:
                label, value = field.groups()
                value = value.strip()
                if label == "原址链接" and value.startswith(("https://", "http://")):
                    value = f"<{value}>"
                lines.append(f"\n#### **{label}**\n")
                if value:
                    lines.append(value)
            elif line.startswith("  "):
                # Subpoints in older reports become top-level lists below the field heading.
                current = line[2:]
                kind = _list_kind(current)
                same_list = kind and kind == _list_kind(lines[-1])
                if lines[-1] and not lines[-1].endswith("\n") and not same_list:
                    lines.append("")
                lines.append(current)
            else:
                lines.append(line)
        sections.append("\n".join(lines).strip())
    lead = re.search(r"(?m)^>\s*(.+)$", report)
    intro = lead.group(1).strip() if lead else f"本期 {len(parts)} 条，来源与推演分开列。"
    return re.sub(r"\n{3,}", "\n\n", intro + "\n\n" + "\n\n---\n\n".join(sections))


def convert_md_to_wechat_html(md_text: str, titles: list[str] | None = None) -> str:
    """生成带【标题单点复制 + 富文本正文一键复制】工作台的莫奈黄公众号 HTML"""
    cleaned_md = re.sub(r"\n{3,}", "\n\n", md_text.strip())

    html_body = render_md(cleaned_md)

    # 莫奈黄纯色色板（100% 通过微信深色模式检测）
    styles = {
        "h1": (
            "font-size: 19px; font-weight: bold; color: #2C2418; "
            "margin: 16px 0 18px; line-height: 1.4; text-align: center; "
            "padding-bottom: 10px; border-bottom: 2px solid #E8C568;"
        ),
        "h2": (
            "font-size: 16px; font-weight: bold; color: #7A5210; "
            "border-left: 4px solid #E0A836; padding-left: 10px; "
            "margin: 22px 0 10px; line-height: 1.4;"
        ),
        "h3": (
            "display: block; font-size: 17px; font-weight: bold; color: #5C3D0C; "
            "background-color: #FDF3D7; border-left: 4px solid #E0A836; "
            "padding: 6px 14px; border-radius: 4px; "
            "margin: 22px 0 10px; line-height: 1.4; max-width: 100%; "
            "box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word;"
        ),
        "h4": "font-size: 15px; line-height: 1.6; margin: 18px 0 6px; color: #805309;",
        "p": (
            "font-size: 15px; color: #3A3327; line-height: 1.72; "
            "margin: 0 0 11px; letter-spacing: 0.4px;"
        ),
        "ul": (
            "padding-left: 18px; margin: 4px 0 14px; color: #3A3327; "
            "font-size: 15px; line-height: 1.72;"
        ),
        "ol": (
            "padding-left: 18px; margin: 4px 0 14px; color: #3A3327; "
            "font-size: 15px; line-height: 1.72;"
        ),
        "li": "margin-bottom: 6px;",
        "blockquote": (
            "background-color: #FDF8EB; border-left: 3px solid #D49B2A; "
            "padding: 10px 14px; margin: 12px 0 16px; color: #66583E; "
            "font-size: 14px; line-height: 1.68; border-radius: 4px;"
        ),
        "strong": (
            "color: #9E5E08; font-weight: 600; "
            "background-color: #FEF5D8; padding: 1px 4px; border-radius: 3px;"
        ),
        "code": (
            "background-color: #F7EED6; color: #8C4A08; padding: 2px 5px; "
            "border-radius: 3px; font-size: 13px; font-family: Menlo, Monaco, Consolas, monospace;"
        ),
        "hr": "border: none; border-top: 1px dashed #E6CFA0; margin: 22px 0;",
        "a": "color: #875208; text-decoration: underline; word-break: break-all;",
    }

    for tag, style in styles.items():
        html_body = re.sub(
            rf"<{tag}(\s[^>]*)?>",
            lambda m, t=tag, s=style: f'<{t} style="{s}"{m.group(1) or ""}>',
            html_body,
        )

    # 构建顶部独立标题挑选区
    title_items_html = ""
    for idx, t in enumerate(titles or [], 1):
        escaped_t = html.escape(t)
        title_items_html += f"""
        <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; background:#FFFDF9; border:1px solid #EFE2C4; padding:10px 12px; border-radius:8px; margin-bottom:8px;">
            <span id="title-text-{idx}" style="font-size:14px; color:#3B3427; font-weight:500;">{escaped_t}</span>
            <button onclick="copyPlainText('title-text-{idx}', this)" style="flex-shrink:0; background:#FDF3D7; color:#7A5210; border:1px solid #E2A93B; border-radius:6px; padding:5px 10px; font-size:12px; font-weight:bold; cursor:pointer;">复制标题</button>
        </div>"""

    titles_panel = f"""
    <div style="max-width:650px; margin:0 auto 18px; background:#FAF5E8; border:1px solid #EAD8B1; border-radius:12px; padding:16px;">
        <div style="font-size:13px; font-weight:bold; color:#7A5210; margin-bottom:10px;">📌 备选爆款标题（点击右侧直接复制纯文本）</div>
        {title_items_html or '<div style="font-size:13px; color:#888;">暂无备选标题</div>'}
    </div>
    """

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>微信公众号发布工作台（莫奈黄定制版）</title>
</head>
<body style="margin:0; padding:16px; background-color:#F6F3EC; font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;">

{titles_panel}

<div style="max-width:650px; margin:0 auto; background:#FFFFFF; border:1px solid #EAE2D0; border-radius:12px; padding:16px 20px 26px; box-shadow:0 2px 10px rgba(0,0,0,0.03);">
    <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; border-bottom:1px solid #F0E6CE; padding-bottom:12px; margin-bottom:18px;">
        <span style="font-size:13px; font-weight:bold; color:#7A5210;">📄 正文预览（适配深色模式）</span>
        <button id="copy-body-btn" onclick="copyRichBody(this)" style="flex-shrink:0; white-space:nowrap; background:#D49B2A; color:#FFFFFF; border:none; border-radius:6px; padding:7px 14px; font-size:13px; font-weight:bold; cursor:pointer;">✨ 一键复制正文</button>
    </div>

    <section id="wechat-article-body" style="overflow-wrap: anywhere; font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;">
{html_body}
    </section>
</div>

<script>
function copyPlainText(elementId, btn) {{
    const text = document.getElementById(elementId).innerText;
    navigator.clipboard.writeText(text).then(() => {{
        const orig = btn.innerText;
        btn.innerText = '已复制 ✓';
        btn.style.background = '#D49B2A';
        btn.style.color = '#FFF';
        setTimeout(() => {{
            btn.innerText = orig;
            btn.style.background = '#FDF3D7';
            btn.style.color = '#7A5210';
        }}, 1800);
    }});
}}

function copyRichBody(btn) {{
    const container = document.getElementById('wechat-article-body');
    const range = document.createRange();
    range.selectNodeContents(container);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    try {{
        document.execCommand('copy');
        selection.removeAllRanges();
        const orig = btn.innerText;
        btn.innerText = '已复制，去粘贴 ✓';
        btn.style.background = '#2E7D32';
        setTimeout(() => {{
            btn.innerText = orig;
            btn.style.background = '#D49B2A';
        }}, 2500);
    }} catch (err) {{
        alert('复制失败，请手动选中正文区域复制');
    }}
}}
</script>
</body>
</html>"""
    return full_html
