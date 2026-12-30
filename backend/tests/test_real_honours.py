import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))

from build_real_honours import same_birthday  # noqa: E402
from wiki_honours import birth_date, career_text, club_career, honours, tidy, won_years  # noqa: E402

PAGE = """{{Infobox football biography
| birth_date = {{birth date and age|1999|3|4|df=y}}
| years1 = 2016–2018 | clubs1 = x
| years1 = 2016–2018
| clubs1 = [[AS Example]]
| years2 = 2017–2018
| clubs2 = → [[FC Loan]] (loan)
| years3 = 2018–
| clubs3 = [[Real Sample]]
}}
Text.<ref>noise [[2011]]</ref>
==Honours==
'''Real Sample'''
* [[La Liga]]: [[2019–20 La Liga|2019–20]], 2021–22; runner-up: 2022–23
* [[UEFA Cup|European thing]]: 2020
'''Country'''
* [[FIFA World Cup]] runner-up: [[2022 FIFA World Cup|2022]]
* [[Copa América]]: 2021
'''Individual'''
* [[Ballon d'Or]]: 26th ([[2021 Ballon d'Or|2021]]), 1st (2023)
* [[FIFA FIFPro World11|FIFA World 11]]: 2022
* La Liga Player of the Month: May 2021
==References==
* [[Serie A]]: 2001–02
"""


def test_honours_are_read_per_club_without_places_and_monthly_prizes():
    assert honours(PAGE) == [
        ("Real Sample", "La Liga", [(2019, True), (2021, True)]),
        ("Real Sample", "UEFA Cup", [(2020, False)]),
        ("Country", "Copa América", [(2021, False)]),
        ("Individual", "Ballon d'Or", [(2023, False)]),
    ]


def test_trophy_names_lose_counts_and_years():
    assert [tidy(n) for n in ("Scottish Cup (3)", "2024 Gold Cup", "Copa Sudamericana: 2026", "Elitettan winner", "Asian Games -",
                              "Serie A (women)")] == ["Scottish Cup", "Gold Cup", "Copa Sudamericana", "Elitettan",
                                                      "Asian Games",
                                                      "Serie A (women)"]


def test_only_a_first_place_is_a_win():
    assert won_years(" 26th (2021), 27th (2023)") == []
    assert won_years(" 2021 (26th), 2024 (1st)") == [(2024, False)]


def test_career_and_birth_date_and_the_kept_text_reads_the_same():
    assert birth_date(PAGE) == "1999-03-04"
    assert club_career(PAGE) == [(2016, 2018, "AS Example", False), (2017, 2018, "FC Loan", True),
                                 (2018, None, "Real Sample", False)]
    kept = career_text(PAGE)
    assert honours(kept) == honours(PAGE) and club_career(kept) == club_career(PAGE)
    assert "References" not in kept


def test_birth_dates_in_words_and_small_slips():
    assert birth_date("{{Birth date and age|2005|November|10|df=y}}") == "2005-11-10"
    assert birth_date("{{bda|2007|5|3|df=y}}") == "2007-05-03"
    assert birth_date("| birth_date = June 16, 2004") == birth_date("| birth_date = 16 June 2004<br>") == "2004-06-16"
    page = {"title": "Eric Garcia (footballer, born 2001)", "born": "2001-01-08"}
    assert same_birthday("Eric García (footballer, born 2001)", page, "2001-01-09")
    assert not same_birthday("Eric García (footballer, born 2001)", page, "2001-03-19")
    assert not same_birthday("Luis García", page, "2001-01-09")
