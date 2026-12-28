from rules import classify_contact, classify_deal


def utms(source="", medium="", campaign=""):
    return {"source": source, "medium": medium, "campaign": campaign}


CLEAN = utms("google", "cpc", "spring_demo")


def test_clean():
    assert classify_contact(CLEAN)[0] == "clean"


def test_missing():
    assert classify_contact(utms())[0] == "missing"


def test_none_from_hubspot_counts_as_blank():
    assert classify_contact({"source": None, "medium": None, "campaign": None})[0] == "missing"


def test_partial_names_the_gap():
    assert classify_contact(utms("google", "cpc")) == ("partial", "missing campaign")


def test_unfilled_placeholder():
    assert classify_contact(utms("facebook", "paid_social", "{{campaign.name}}"))[0] == "broken"


def test_junk_value():
    assert classify_contact(utms("google", "cpc", "undefined"))[0] == "broken"


def test_capitals_are_untidy_not_untraced():
    assert classify_contact(utms("Google", "cpc", "spring_demo"))[0] == "untidy"


def test_no_contact():
    assert classify_deal([])[0] == "no_contact"


def test_best_contact_wins():
    assert classify_deal([utms(), CLEAN])[0] == "clean"
