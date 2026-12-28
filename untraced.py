"""Untraced: how much of a HubSpot pipeline can't be traced to a campaign?

python untraced.py            read your HubSpot account
python untraced.py --sample   use the sample file, no account needed
Add --check to compare the results with the answer key.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from hubspot_client import HubSpotClient, HubSpotError
from report import money, write_csv, write_html
from rules import STATUS_ORDER, UNTRACED, classify_deal

HERE = Path(__file__).parent
SAMPLE = HERE / "sample_data" / "import_to_hubspot.csv"
NO_CONTACT = HERE / "sample_data" / "add_by_hand.csv"
ANSWERS = HERE / "sample_data" / "answer_key.csv"
OUTPUT = HERE / "output"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_sample():
    """Read the sample files into the same shape HubSpot data comes in."""
    deals = []
    for i, row in enumerate(read_csv(SAMPLE) + read_csv(NO_CONTACT), start=1):
        contacts = []
        if row.get("Email"):
            contacts = [{f: row[f"utm_{f}"] for f in ("source", "medium", "campaign")}]
        deals.append({
            "id": str(i),
            "name": row["Deal Name"],
            "amount": row["Amount"],
            "lost": row["Deal Stage"] == "Closed Lost",
            "contacts": contacts,
        })
    return deals


def load_hubspot():
    load_dotenv(HERE / ".env")
    token = os.getenv("HUBSPOT_TOKEN", "").strip()
    if not token or token.startswith("paste-"):
        raise HubSpotError("No key found. Copy .env.example to .env and paste your service key in.")
    properties = {
        f: os.getenv(f"UTM_{f.upper()}_PROPERTY", f"utm_{f}") for f in ("source", "medium", "campaign")
    }
    return HubSpotClient(token, properties).load()


def analyse(deals):
    """Label every open or won deal and add up the money."""
    kept = [d for d in deals if not d["lost"]]
    no_amount = 0
    for d in kept:
        if d["amount"] in (None, ""):
            no_amount += 1
        d["amount"] = float(d["amount"] or 0)
        d["status"], d["reason"] = classify_deal(d["contacts"])

    by_status = {s: {"deals": 0, "amount": 0.0} for s in STATUS_ORDER}
    by_reason = {}
    for d in kept:
        by_status[d["status"]]["deals"] += 1
        by_status[d["status"]]["amount"] += d["amount"]
        if d["status"] in UNTRACED:
            group = by_reason.setdefault(d["reason"], {"deals": 0, "amount": 0.0})
            group["deals"] += 1
            group["amount"] += d["amount"]

    total = sum(d["amount"] for d in kept)
    untraced = sum(by_status[s]["amount"] for s in UNTRACED)
    summary = {
        "total_amount": total,
        "untraced_amount": untraced,
        "untraced_share": untraced / total if total else 0,
        "by_status": by_status,
        "by_reason": sorted(by_reason.items(), key=lambda x: -x[1]["amount"]),
        "fix_first": sorted((d for d in kept if d["status"] in UNTRACED), key=lambda d: -d["amount"]),
        "lost": len(deals) - len(kept),
        "no_amount": no_amount,
    }
    return kept, summary


def check(kept):
    """Compare every deal with the answer key. Return True if all match."""
    expected = {r["Deal Name"]: r for r in read_csv(ANSWERS)}
    actual = {d["name"]: d for d in kept}
    problems = []
    for name, row in expected.items():
        if name not in actual:
            problems.append(f"{name}: not found")
        elif actual[name]["status"] != row["Expected Status"]:
            problems.append(f"{name}: expected {row['Expected Status']}, got {actual[name]['status']}")
        elif actual[name]["amount"] != float(row["Amount"] or 0):
            problems.append(f"{name}: expected amount {row['Amount']}, got {actual[name]['amount']}")
    problems += [f"{name}: in the results but not in the answer key" for name in actual if name not in expected]
    if len(actual) != len(kept):
        problems.append("two or more deals share a name, so the import may have run twice")
    if problems:
        print(f"\nCHECK FAILED: {len(problems)} problem(s)")
        for p in problems:
            print("  -", p)
        return False
    print(f"\nCHECK PASSED: all {len(expected)} deals match the answer key.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Find pipeline that can't be traced to a campaign.")
    parser.add_argument("--sample", action="store_true", help="use the sample file instead of HubSpot")
    parser.add_argument("--check", action="store_true", help="compare results with the answer key")
    args = parser.parse_args()

    try:
        deals = load_sample() if args.sample else load_hubspot()
    except HubSpotError as error:
        sys.exit(f"Stopped: {error}")
    except OSError as error:
        sys.exit(f"Stopped: couldn't connect or open a file. {error}")

    kept, summary = analyse(deals)
    OUTPUT.mkdir(exist_ok=True)
    source_name = "sample file (made-up data)" if args.sample else "HubSpot account"
    write_html(summary, OUTPUT / "report.html", source_name)
    write_csv(kept, OUTPUT / "findings.csv")

    print(f"Pipeline checked: {money(summary['total_amount'])} across {len(kept)} deals")
    print(f"Can't be traced:  {money(summary['untraced_amount'])} ({summary['untraced_share']:.1%})")
    print("Report saved to output/report.html")
    if args.check and not check(kept):
        sys.exit(1)


if __name__ == "__main__":
    main()
