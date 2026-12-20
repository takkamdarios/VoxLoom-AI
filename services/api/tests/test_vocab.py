from app.services.vocab import find_forbidden


def test_forbidden_word_case_and_accents():
    hits = find_forbidden(
        "This is Guaranteed Viral content",
        ["guaranteed viral"],
        {"guaranteed viral": "evidence-supported growth"},
    )
    assert len(hits) == 1
    assert hits[0]["replacement"] == "evidence-supported growth"


def test_whole_word_avoids_false_positive():
    hits = find_forbidden("hacking the system carefully", ["hack the algorithm"])
    assert hits == []


def test_unicode_normalization():
    # composed vs decomposed accents should still match after NFKC+casefold
    hits = find_forbidden("CAFÉ special", ["café"])
    assert len(hits) == 1
