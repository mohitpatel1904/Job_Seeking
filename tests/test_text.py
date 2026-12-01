"""Text cleanup helpers. Title classification is tested in test_roles.py."""

from jobmarket.text import dedup_key, guess_language, html_to_text, normalize_title


def test_gender_suffix_removed_from_title():
    assert normalize_title("Data Engineer (m/w/d)") == "data engineer"
    assert normalize_title("Data Engineer (f/m/x)") == "data engineer"
    assert normalize_title("Data Engineer m/w/d") == "data engineer"


def test_dedup_key_ignores_legal_form_umlauts_and_gender_tag():
    a = dedup_key("Data Engineer (m/w/d)", "Müller Analytics GmbH", "Munich")
    b = dedup_key("Data Engineer (f/m/x)", "Mueller Analytics", "München")
    assert a == b


def test_html_to_text():
    assert html_to_text("<p>Python &amp; SQL</p><ul><li>dbt</li></ul>") == "Python & SQL\ndbt"


def test_guess_language():
    assert guess_language("Wir suchen eine Person mit Erfahrung in der Datenverarbeitung und Python für unser Team") == "de"
    assert guess_language("We are looking for an engineer with experience in Python and SQL for our team") == "en"
