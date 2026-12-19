"""Раздели на Navigation General (ATON, METEO ...) като етикет пред въпроса, със пълно име при посочване."""
import io
import json

import openpyxl

from app.services.question_tag import TAG_TITLES, apply_category_tags, split_tag, tag_from_category, tag_title, with_tags

SECTIONS = {'ATON': 'Aids to Navigation', 'METEO': 'Meteorology', 'INSTR': 'Instruments', 'ASTRO': 'Astronomy', 'CHARTS': 'Charts',
            'PROC': 'Procedures', 'TIDES': 'Tides and Currents', 'RULES': 'Rules'}


def test_every_section_abbreviation_is_a_tag_with_a_full_name():
    for abbr, name in SECTIONS.items():
        assert tag_from_category(abbr) == abbr and tag_from_category(f' {abbr.lower()} ') == abbr
        assert tag_title(abbr) == name
    assert tag_title('INL') == 'Inland' and tag_title('INT') == 'International' and tag_title('INT/INL')
    assert tag_title('XYZ') is None and set(SECTIONS) <= set(TAG_TITLES)


def test_long_section_names_and_mode_texts_still_work():
    assert tag_from_category('Aids') == 'ATON' and tag_from_category('Meteorology') == 'METEO'
    assert tag_from_category('INLAND ONLY') == 'INL' and tag_from_category('BOTH INTERNATIONAL & INLAND') == 'INT/INL'
    assert tag_from_category('Mechanics') is None and tag_from_category('') is None


def test_apply_and_with_tags_add_the_title_only_for_tagged_questions():
    qs = apply_category_tags([{'question': 'A?', 'category': 'ATON'}, {'question': 'B?', 'category': ''}], 'US')
    assert qs[0]['tag'] == 'ATON' and 'category' not in qs[0] and 'tag' not in qs[1]
    out = with_tags(qs)
    assert out[0]['tag_title'] == 'Aids to Navigation' and 'tag_title' not in out[1]
    assert split_tag('[METEO] Which front?') == ('METEO', 'Which front?')
    assert apply_category_tags([{'question': 'A?', 'category': 'ATON'}], 'BG') == [{'question': 'A?'}]


def test_xlsx_import_with_section_column_shows_badge_with_title(db, admin_user, app, client):
    from app.models.test import Test
    from tests.integration.test_option_images import _login_admin
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Questions'
    ws.append(['No', 'Category', 'Question', 'Answer A', 'Answer B', 'Answer C', 'Answer D', 'Correct answer'])
    ws.append([1, 'ATON', 'What is a daymark?', 'one', 'two', 'three', 'four', 'A'])
    ws.append([2, 'METEO', 'What is a front?', 'one', 'two', 'three', 'four', 'B'])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    c = _login_admin(app, admin_user)
    r = c.post('/admin/tests/upload', data={'file': (buf, 'nav.xlsx'), 'tonnage': 'over_500', 'administration': 'US', 'title': 'NAVSEC',
                                            'category': 'deck', 'level': 'Operational Level'}, content_type='multipart/form-data')
    assert r.get_json()['success'], r.get_data(as_text=True)
    t = Test.query.filter_by(title='NAVSEC').first()
    assert [q.get('tag') for q in json.loads(t.questions_json)] == ['ATON', 'METEO']
    t.is_demo = True
    db.session.commit()
    html = client.get(f'/demo/test/{t.id}?mode=test').get_data(as_text=True)
    assert '>ATON</span>' in html and 'Aids to Navigation' in html
