"""USCG deck positions and the exams a module belongs to (services/us_deck.py)."""
import json

from app.services import us_deck


def test_every_position_of_every_area_is_listed_once_with_a_code():
    codes = [c for rows in us_deck.AREAS.values() for c, _label, _stripes in rows]
    assert len(codes) == len(set(codes))
    assert set(us_deck.AREAS) == {'oceans_near_coastal', 'great_lakes_inland', 'river', 'additional', 'towing_vessel', 'modu'}
    assert all(1 <= s <= 4 for rows in us_deck.AREAS.values() for _c, _l, s in rows)


def test_every_position_has_modules_except_the_pages_not_imported_yet():
    missing = [c for rows in us_deck.AREAS.values() for c, _l, _s in rows if c not in us_deck.EXAM_MODULES]
    assert missing == ['RVR03']          # its page is not imported yet


def test_a_module_belongs_to_every_exam_that_contains_it():
    rules = us_deck.exam_codes_for_title('Q100 Rules of the Road: International and Inland')
    assert {'ONC01', 'ONC03', 'GLI01', 'FCP01', 'TV01', 'MODU01', 'OSV01', 'UFV02'} <= set(rules)
    assert 'RVR01' not in rules            # rivers use Q300 (Inland rules)
    assert us_deck.exam_codes_for_title('Q460-Auxiliary Sail') == ['AXS01']
    assert us_deck.exam_codes_for_title('Q461') == ['AT01']


def test_a_title_without_a_known_q_code_has_no_exams():
    assert us_deck.exam_codes_for_title('Rules of the Road') == []
    assert us_deck.exam_codes_for_title('Q1000 x') == []
    assert us_deck.exam_codes_for_title('Q999 unknown') == []
    assert us_deck.exam_codes_for_title(None) == []


def test_codes_round_trip_and_bad_values_are_ignored():
    assert us_deck.load_codes(us_deck.dump_codes(['ONC01', 'GLI01'])) == ['ONC01', 'GLI01']
    assert us_deck.dump_codes([]) is None
    assert us_deck.load_codes(None) == [] and us_deck.load_codes('not json') == [] and us_deck.load_codes('[1, "ONC01"]') == ['ONC01']


def test_positions_json_is_what_the_page_reads():
    data = json.loads(us_deck.positions_json())
    assert data['river'][0] == {'code': 'RVR01', 'label': 'Master · Unlimited Tonnage', 'stripes': 4}
    assert [p['code'] for p in data['modu']] == ['MODU01', 'MODU02', 'MODU03']
