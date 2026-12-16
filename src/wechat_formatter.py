import re
import markdown

def convert_md_to_wechat_html(md_text: str) -> str:
    """将 Markdown 转换为自带内联样式的微信公众号完美排版 HTML"""
    html_body = markdown.markdown(
        md_text,
        extensions=["extra", "sane_lists", "nl2br"]
    )

    # 微信编辑器内联样式映射表（科技蓝极简商务风）
    styles = {
        "h1": "font-size: 20px; font-weight: bold; color: #1a1a1a; margin: 24px 0 16px; line-height: 1.4; text-align: center;",
        "h2": "font-size: 17px; font-weight: bold; color: #0f52ba; border-left: 4px solid #0f52ba; padding-left: 10px; margin: 26px 0 12px; line-height: 1.4;",
        "h3": "font-size: 16px; font-weight: bold; color: #1f2329; background: #f2f6fc; padding: 8px 12px; border-radius: 6px; margin: 22px 0 10px; line-height: 1.4;",
        "p": "font-size: 15px; color: #333333; line-height: 1.75; margin: 0 0 14px; letter-spacing: 0.5px;",
        "ul": "padding-left: 20px; margin: 0 0 16px; color: #333333; font-size: 15px; line-height: 1.75;",
        "ol": "padding-left: 20px; margin: 0 0 16px; color: #333333; font-size: 15px; line-height: 1.75;",
        "li": "margin-bottom: 8px;",
        "blockquote": "background: #f7f8fa; border-left: 3px solid #8a94a6; padding: 12px 14px; margin: 14px 0 18px; color: #555555; font-size: 14px; line-height: 1.7; border-radius: 0 6px 6px 0;",
        "strong": "color: #0f52ba; font-weight: 600;",
        "code": "background: #f0f2f5; color: #d63384; padding: 2px 5px; border-radius: 4px; font-size: 13px; font-family: Menlo, Monaco, Consolas, monospace;",
        "hr": "border: none; border-top: 1px dashed #dcdfe6; margin: 24px 0;",
        "a": "color: #0f52ba; text-decoration: none; word-break: break-all;",
    }

    for tag, style in styles.items():
        html_body = re.sub(
            rf"<{tag}(\s[^>]*)?>",
            lambda m, t=tag, s=style: f'<{t} style="{s}"{m.group(1) or ""}>',
            html_body,
        )

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>微信公众号排版预览（全选复制即可）</title>
</head>
<body style="background:#f5f5f5; padding:20px; margin:0;">
<div style="max-width:677px; margin:0 auto; background:#ffffff; padding:24px 20px; border-radius:8px; box-shadow:0 2px 10px rgba(0,0,0,0.05);">
<section style="font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;">
{html_body}
</section>
</div>
</body>
</html>"""
    return full_html