import re
import markdown

def convert_md_to_wechat_html(md_text: str) -> str:
    """将 Markdown 转换为自带内联样式的【莫奈黄艺术美学】微信公众号排版 HTML"""
    html_body = markdown.markdown(
        md_text,
        extensions=["extra", "sane_lists", "nl2br"]
    )

    # 莫奈黄主题色板：
    # 主金黄: #D49B2A | 浅奶油黄底: #FDF8EB | 暖米纸底: #FAF3E0 | 深橄榄褐字: #3B3427 | 琥珀强调: #B87314
    styles = {
        "h1": (
            "font-size: 20px; font-weight: bold; color: #2E261B; "
            "margin: 22px 0 18px; line-height: 1.45; text-align: center; "
            "padding-bottom: 12px; border-bottom: 2px solid #F0D999;"
        ),
        "h2": (
            "font-size: 17px; font-weight: bold; color: #7A5210; "
            "border-left: 4px solid #E2A93B; padding-left: 10px; "
            "margin: 26px 0 12px; line-height: 1.4;"
        ),
        "h3": (
            "font-size: 16px; font-weight: bold; color: #5C3D0C; "
            "background: linear-gradient(90deg, #FDF3D7 0%, #FFFDF7 100%); "
            "border-left: 4px solid #E2A93B; "
            "padding: 9px 12px; border-radius: 0 8px 8px 0; "
            "margin: 24px 0 12px; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"
        ),
        "p": (
            "font-size: 15px; color: #3B3427; line-height: 1.8; "
            "margin: 0 0 15px; letter-spacing: 0.6px; text-align: justify;"
        ),
        "ul": (
            "padding-left: 18px; margin: 0 0 16px; color: #3B3427; "
            "font-size: 15px; line-height: 1.8;"
        ),
        "ol": (
            "padding-left: 18px; margin: 0 0 16px; color: #3B3427; "
            "font-size: 15px; line-height: 1.8;"
        ),
        "li": "margin-bottom: 8px;",
        "blockquote": (
            "background: #FDF8EB; border: 1px solid #F2E2B6; border-left: 4px solid #D49B2A; "
            "padding: 12px 14px; margin: 14px 0 18px; color: #66583E; "
            "font-size: 14px; line-height: 1.75; border-radius: 6px;"
        ),
        "strong": (
            "color: #9E5E08; font-weight: 600; "
            "background: #FEF6DC; padding: 1px 4px; border-radius: 3px;"
        ),
        "code": (
            "background: #F7EED6; color: #8C4A08; padding: 2px 6px; "
            "border-radius: 4px; font-size: 13px; font-family: Menlo, Monaco, Consolas, monospace;"
        ),
        "hr": "border: none; border-top: 1px dashed #E6CFA0; margin: 26px 0;",
        "a": "color: #B87314; text-decoration: underline; word-break: break-all;",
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
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>微信公众号排版预览（莫奈黄定制版）</title>
</head>
<body style="background:#F4EFE4; padding:16px; margin:0;">
<div style="max-width:677px; margin:0 auto; background:#FFFDF9; padding:26px 20px; border-radius:12px; border:1px solid #EFE4CA; box-shadow:0 4px 16px rgba(180,140,60,0.08);">
<section style="font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;">
{html_body}
</section>
</div>
</body>
</html>"""
    return full_html
