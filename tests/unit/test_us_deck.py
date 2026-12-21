"""USCG deck positions and the exams the admin places a test under (services/us_deck.py)."""
import json

from app.services import us_deck


def test_every_position_of_every_area_is_listed_once_with_a_code():
    codes = [c for rows in us_deck.AREAS.values() for c, _label, _stripes in rows]
    assert len(codes) == len(set(codes)) and tuple(codes) == us_deck.ALL_CODES
    assert set(us_deck.AREAS) == {'oceans_near_coastal', 'great_lakes_inland', 'river', 'additional', 'towing_vessel', 'modu'}
    assert set(us_deck.AREA_LABELS) == set(us_deck.AREAS)
    assert all(1 <= s <= 4 for rows in us_deck.AREAS.values() for _c, _l, s in rows)


def test_chosen_codes_are_checked_and_put_in_position_order():
    assert us_deck.clean_codes('["GLI01", "ONC03", "ONC01"]') == ['ONC01', 'ONC03', 'GLI01']
    assert us_deck.clean_codes('["ONC01", "ONC01"]') == ['ONC01']
    assert us_deck.clean_codes('[]') == [] and us_deck.clean_codes(None) == [] and us_deck.clean_codes('') == []


def test_unknown_or_malformed_codes_are_refused():
    for bad in ('["XYZ99"]', '["onc01"]', '"ONC01"', '{"a": 1}', 'not json', '[1]'):
        assert us_deck.clean_codes(bad) is None


def test_codes_round_trip_and_bad_values_are_ignored():
    assert us_deck.load_codes(us_deck.dump_codes(['ONC01', 'GLI01'])) == ['ONC01', 'GLI01']
    assert us_deck.dump_codes([]) is None
    assert us_deck.load_codes(None) == [] and us_deck.load_codes('not json') == [] and us_deck.load_codes('[1, "ONC01"]') == ['ONC01']


def test_positions_json_is_what_the_page_reads():
    data = json.loads(us_deck.positions_json())
    assert data['river'][0] == {'code': 'RVR01', 'label': 'Master · Unlimited Tonnage', 'stripes': 4}
    assert [p['code'] for p in data['modu']] == ['MODU01', 'MODU02', 'MODU03']
