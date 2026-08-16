import pytest
from llm_normalizer import _looks_like_nav_link, _looks_like_cookie_notice, _truncate_markdown

def test_looks_like_nav_link():
    assert _looks_like_nav_link("[Home](/home)") is True
    assert _looks_like_nav_link("[About Us](/about)") is True
    # Should not strip a registration link
    assert _looks_like_nav_link("[Register Here](/register)") is False
    # Not a standalone link
    assert _looks_like_nav_link("Click [Home](/home) to return") is False

def test_looks_like_cookie_notice():
    assert _looks_like_cookie_notice("We use cookies to improve your experience.") is True
    # Too long to be a simple banner, might be a real sentence mentioning privacy
    long_sentence = "The organizers value your privacy and have established a strict policy that governs how all the data from the registration forms will be used during the hackathon."
    assert _looks_like_cookie_notice(long_sentence) is False

def test_truncate_markdown():
    md = """
[Home](/home)
[Register Here](/register)
We use cookies to improve your experience.
Join our awesome hackathon!
    """
    truncated = _truncate_markdown(md, max_chars=1000)
    assert "[Home]" not in truncated
    assert "cookies" not in truncated
    assert "[Register Here](/register)" in truncated
    assert "Join our awesome hackathon!" in truncated
