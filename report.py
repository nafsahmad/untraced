"""Turn the results into a web page and a spreadsheet."""
import csv
from html import escape

LABELS = {
    "clean": "Clean",
    "untidy": "Traceable, but untidy",
    "partial": "Some UTMs missing",
    "broken": "Broken UTMs",
    "missing": "No UTMs at all",
    "no_contact": "No contact linked",
}

STYLE = """
body{font-family:system-ui,sans-serif;max-width:820px;margin:40px auto;padding:0 20px;color:#1d2733;line-height:1.5}
.big{font-size:52px;font-weight:700;margin:0;color:#a63d1f}
.sub{font-size:18px;margin:4px 0 28px}
table{width:100%;border-collapse:collapse;margin:8px 0 32px}
th,td{text-align:left;padding:9px 8px;border-bottom:1px solid #dde2e8}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.note{color:#56616e;font-size:14px}
"""


def money(value):
    return f"${value:,.0f}"


def table(headers, rows):
    """Build a table. Columns whose header starts with # are numbers."""
    head = "".join(
        f'<th class="{"n" if h.startswith("#") else ""}">{escape(h.lstrip("#"))}</th>' for h in headers
    )
    body = ""
    for row in rows:
        cells = "".join(
            f'<td class="{"n" if h.startswith("#") else ""}">{escape(str(v))}</td>'
            for h, v in zip(headers, row)
        )
        body += f"<tr>{cells}</tr>"
    return f"<table><tr>{head}</tr>{body}</table>"


def write_html(summary, path, source_name):
    s = summary
    by_status = [
        (LABELS[k], v["deals"], money(v["amount"])) for k, v in s["by_status"].items() if v["deals"]
    ]
    reasons = [(r, v["deals"], money(v["amount"])) for r, v in s["by_reason"]]
    top = [(d["name"], money(d["amount"]), d["reason"]) for d in s["fix_first"][:5]]
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Untraced report</title>
<style>{STYLE}</style></head><body>
<p class="note">Untraced report. Data: {escape(source_name)}</p>
<p class="big">{money(s["untraced_amount"])}</p>
<p class="sub">of {money(s["total_amount"])} in pipeline ({s["untraced_share"]:.1%}) can't be traced to a campaign.</p>
<h2>Fix these deals first</h2>{table(["Deal", "#Amount", "Problem"], top)}
<h2>What's going wrong</h2>{table(["Problem", "#Deals", "#Amount"], reasons)}
<h2>The whole pipeline</h2>{table(["Status", "#Deals", "#Amount"], by_status)}
<p class="note">Counts open and won deals, each one once. Left out: {s["lost"]} lost deals.
Deals with no amount: {s["no_amount"]} (counted as $0). A deal with no UTMs isn't always a tracking
mistake. Some come from referrals or organic search.</p>
</body></html>"""
    path.write_text(page, encoding="utf-8")


def write_csv(deals, path):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["deal_id", "deal", "amount", "status", "reason"])
        for d in deals:
            # A leading apostrophe stops a spreadsheet running a deal name as a formula.
            name = "'" + d["name"] if d["name"][:1] in "=+-@" else d["name"]
            writer.writerow([d["id"], name, d["amount"], d["status"], d["reason"]])
