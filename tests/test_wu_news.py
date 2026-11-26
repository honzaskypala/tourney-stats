"""Warhammer Underworlds: the newest news, which decides the rolling periods offered (wu_news.py)."""
from games import wu_news

INFO = {"documents": [{"title": "Core Rules", "updated": "2026-02-11"},
                      {"title": "Rules Update", "updated": "2026-02-11"},
                      {"title": "Organised Play: Format Rules", "updated": "2026-11-20"}],
        "warbands": [{"title": "Brethren of the Bolt", "created": "2025-03-05"}],
        "checked": "2026-11-26"}


def test_news_documents_and_warband_rules():
    news = wu_news.news(INFO, {}, {}, "2018-01-01", "2026-11-26")
    assert news[0] == ("2025-03-05", "warband rules: Brethren of the Bolt"), news
    assert news[-1] == ("2026-11-20", "Organised Play: Format Rules"), news
    # a dashboard ending before a document's newest version does not see it
    assert wu_news.news(INFO, {}, {}, "2018-01-01", "2026-10-31")[-1][0] == "2026-02-11"
    assert wu_news.news(None, {}, {}, "2018-01-01", "2026-10-31") == []


def test_news_first_played_in_data():
    # Thyrielle's Zephyrites (released May / June 2026, first played 20 June with 14 entries) and Nexus of Power are new;
    # a name played fewer than 10 times is a typo or a test; warbands from the start of the data are not new
    first = {"Thyrielle's Zephyrites": "2026-06-20", "Nexus of Power": "2026-03-08", "Typo Warband": "2026-07-01",
             "Sepulchral Guard": "2018-01-16"}
    entries = {"Thyrielle's Zephyrites": 14, "Nexus of Power": 108, "Typo Warband": 3, "Sepulchral Guard": 354}
    news = wu_news.news(None, first, entries, "2018-01-01", "2026-10-31")
    assert news == [("2026-03-08", "first played: Nexus of Power"),
                    ("2026-06-20", "first played: Thyrielle's Zephyrites")], news
    # data starting less than 90 days before: everything would look new
    assert wu_news.news(None, {"Sepulchral Guard": "2026-01-10"}, {"Sepulchral Guard": 50}, "2026-01-01",
                        "2026-10-31") == []
