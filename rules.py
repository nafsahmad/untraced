"""The rules that decide whether a deal can be traced to a campaign."""

FIELDS = ("source", "medium", "campaign")

# Best to worst. If a deal has several contacts, the best one wins.
STATUS_ORDER = ["clean", "untidy", "partial", "broken", "missing", "no_contact"]

# These deals can't be traced to a campaign. "untidy" still can be, so it's left out.
UNTRACED = {"partial", "broken", "missing", "no_contact"}

PLACEHOLDER_MARKS = ("{", "}", "[", "]", "%7b", "%7d")
JUNK_VALUES = {"undefined", "null", "none", "(not set)", "n/a", "test"}
URL_MARKS = ("http:", "https:", "?", "&", "=")


def find_break(value):
    """Return the reason a filled-in value is unusable, or None if it's fine."""
    low = value.strip().lower()
    if any(mark in low for mark in PLACEHOLDER_MARKS):
        return "placeholder never filled in"
    if low in JUNK_VALUES:
        return "junk value"
    if any(mark in low for mark in URL_MARKS):
        return "link pasted into the field"
    return None


def classify_contact(utms):
    """Take {'source':..., 'medium':..., 'campaign':...} and return (status, reason)."""
    values = {f: (utms.get(f) or "").strip() for f in FIELDS}
    blanks = [f for f in FIELDS if not values[f]]

    if len(blanks) == 3:
        return "missing", "no UTMs at all"

    for field in FIELDS:
        problem = find_break(values[field]) if values[field] else None
        if problem:
            return "broken", f"{field}: {problem}"

    if blanks:
        return "partial", "missing " + " and ".join(blanks)

    untidy = [f for f in FIELDS if values[f] != values[f].lower() or " " in values[f]]
    if untidy:
        return "untidy", "capitals or spaces in " + " and ".join(untidy)

    return "clean", ""


def classify_deal(contacts):
    """Judge a deal by its best contact, so each deal is counted once."""
    if not contacts:
        return "no_contact", "no contact linked to the deal"
    results = [classify_contact(c) for c in contacts]
    return min(results, key=lambda r: STATUS_ORDER.index(r[0]))
