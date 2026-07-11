"""
Weekly card-linked offers digest.
Searches the web via Claude and emails the results to the configured address.
"""
import os
import smtplib
import textwrap
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anthropic

CARDS = [
    "Chase Sapphire Preferred",
    "American Express Gold Delta SkyMiles",
]

RECIPIENTS = [
    "vivekgurusamy@gmail.com",
    "m.saumya@gmail.com",
]

PROMPT = textwrap.dedent(f"""\
    You are a personal finance assistant. Search the web and find specific, currently active
    money-saving offers for the following credit cards:

    {chr(10).join(f"- {c}" for c in CARDS)}

    I want ONLY concrete offers where I can save real dollars on real purchases — named merchants,
    specific dollar amounts or percentages off, and expiration dates. Examples of what I want:
    - "Chase Sapphire Reserve: $85 credit toward TSA PreCheck or Global Entry renewal, expires [date]"
    - "Chase Offers: 10% back (up to $X) at [specific merchant], expires [date]"
    - "Amex Offer: $X statement credit after spending $Y at [specific merchant], expires [date]"
    - "Delta SkyMiles Amex: $X off [specific purchase type] through [date]"

    Do NOT include:
    - Welcome bonuses or sign-up offers
    - Standard earn rates (e.g., "earn 3x on dining") — these are permanent, not offers
    - Referral bonuses
    - Generic portal multipliers that are always available

    For each card, search for what specific limited-time offers, statement credits, or card benefits
    are currently active or expiring soon. Be specific — name the merchant, the exact saving, and
    the expiration date. If you can't find a specific active offer for a card, say so clearly rather
    than filling space with generic information.

    Today's date is {date.today().strftime("%B %d, %Y")}.
""")


def research_offers() -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=4096,
        thinking={"type": "adaptive"},
        tools=[{"type": "web_search_20260209", "name": "web_search"}],
        messages=[{"role": "user", "content": PROMPT}],
    ) as stream:
        response = stream.get_final_message()

    parts = []
    for block in response.content:
        if block.type == "text":
            parts.append(block.text)
    return "\n\n".join(parts)


def markdown_to_html(text: str) -> str:
    """Minimal markdown → HTML for bullet points and bold."""
    lines = []
    in_list = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- ") or stripped.startswith("* "):
            if not in_list:
                lines.append("<ul>")
                in_list = True
            item = stripped[2:]
            item = _inline_md(item)
            lines.append(f"  <li>{item}</li>")
        else:
            if in_list:
                lines.append("</ul>")
                in_list = False
            if stripped.startswith("### "):
                lines.append(f"<h3>{_inline_md(stripped[4:])}</h3>")
            elif stripped.startswith("## "):
                lines.append(f"<h2>{_inline_md(stripped[3:])}</h2>")
            elif stripped.startswith("# "):
                lines.append(f"<h1>{_inline_md(stripped[2:])}</h1>")
            elif stripped == "":
                lines.append("<br>")
            else:
                lines.append(f"<p>{_inline_md(stripped)}</p>")
    if in_list:
        lines.append("</ul>")
    return "\n".join(lines)


def _inline_md(text: str) -> str:
    """Convert **bold** and *italic* inline markers."""
    import re
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return text


def build_html(body_text: str, report_date: str) -> str:
    body_html = markdown_to_html(body_text)
    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: Arial, sans-serif; font-size: 15px; color: #222; max-width: 680px; margin: 0 auto; padding: 20px; }}
  h1 {{ color: #1a1a2e; border-bottom: 2px solid #e0e0e0; padding-bottom: 8px; }}
  h2 {{ color: #2c3e6b; margin-top: 28px; }}
  h3 {{ color: #444; }}
  ul {{ padding-left: 20px; }}
  li {{ margin-bottom: 6px; line-height: 1.5; }}
  p {{ line-height: 1.6; }}
  .footer {{ margin-top: 40px; font-size: 12px; color: #888; border-top: 1px solid #e0e0e0; padding-top: 12px; }}
</style>
</head>
<body>
<h1>Card Offers Watch — {report_date}</h1>
{body_html}
<div class="footer">
  Generated automatically every Saturday at 10 am ET via GitHub Actions + Claude.
</div>
</body>
</html>"""


def send_email(subject: str, html_body: str) -> None:
    gmail_address = os.environ["GMAIL_ADDRESS"]
    app_password = os.environ["GMAIL_APP_PASSWORD"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_address
    msg["To"] = ", ".join(RECIPIENTS)
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(gmail_address, app_password)
        server.sendmail(gmail_address, RECIPIENTS, msg.as_string())


def main() -> None:
    report_date = date.today().strftime("%B %d, %Y")
    print(f"Researching card offers for {report_date}...")
    body_text = research_offers()
    print("Research complete. Sending email...")
    html = build_html(body_text, report_date)
    send_email(f"Card Offers Watch — {report_date}", html)
    print("Email sent.")


if __name__ == "__main__":
    main()
