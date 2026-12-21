"""USCG deck exams of the US library: the positions of every navigation area (single source of truth: the exam pages of the USCG National
Maritime Center). One module (a test, e.g. Q100 Rules of the Road) belongs to many exams: the admin uploads it once and chooses the exams
(Test.exam_codes, e.g. ["ONC01", "GLI05"]); the library shows it under every one of those positions.
"""
import json

# area key (static/js/library-tonnage.js LIB_AREA_LABELS) -> positions, highest first: (exam code, title, epaulette stripes)
AREAS = {
    'oceans_near_coastal': (
        ('ONC01', 'Master / Chief Mate · Unlimited Tonnage', 4),
        ('ONC02', 'Second Mate / Third Mate · Unlimited Tonnage', 2),
        ('ONC03', 'Master · Less Than 500-1600 GRT', 4),
        ('ONC04', 'Mate · Less Than 500-1600 GRT', 3),
        ('ONC05', 'Master or Mate · Less Than 200 GRT', 3),
        ('ONC06', 'Master · Less Than 100 GRT', 2),
        ('ONC07', 'OUPV · Near Coastal', 1),
        ('OSV01', 'Master / Chief Mate · Offshore Supply Vessels', 4),
        ('OSV02', 'Mate · Offshore Supply Vessels', 3),
        ('UFV01', 'Master · Uninspected Fishing Vessels', 3),
        ('UFV02', 'Mate · Uninspected Fishing Industry Vessels', 2),
    ),
    'great_lakes_inland': (
        ('FCP01', 'First Class Pilot', 4),
        ('GLI01', 'Master · Unlimited Tonnage', 4),
        ('GLI02', 'Mate · Unlimited Tonnage', 3),
        ('GLI03', 'Master · Less Than 500-1600 GRT', 4),
        ('GLI04', 'Mate · Less Than 500-1600 GRT', 3),
        ('GLI05', 'Master or Mate · Less Than 200 GRT', 3),
        ('GLI06', 'Master or Mate · Less Than 100 GRT', 2),
        ('GLI07', 'OUPV', 1),
        ('GLI08', 'Limited OUPV', 1),
    ),
    'river': (
        ('RVR01', 'Master · Unlimited Tonnage', 4),
        ('RVR02', 'Master · Less Than 500-1600 GRT', 4),
        ('RVR03', 'Mate · Less Than 500-1600 GRT', 3),
        ('RVR04', 'Master or Mate · Less Than 200 GRT', 3),
        ('RVR05', 'Master · Less Than 100 GRT', 2),
    ),
    'additional': (
        ('AXS01', 'Auxiliary Sail Endorsement', 1),
        ('AT01', 'Assistance Towing Endorsement', 1),
    ),
    'towing_vessel': (
        ('TV01', 'Master, Mate and Apprentice Mate · Oceans or Near Coastal', 4),
        ('TV02', 'Master, Mate and Apprentice Mate · Great Lakes and Inland', 4),
        ('TV03', 'Master, Mate and Apprentice Mate · Western Rivers', 4),
    ),
    'modu': (
        ('MODU01', 'Offshore Installation Manager', 4),
        ('MODU02', 'Barge Supervisor', 3),
        ('MODU03', 'Ballast Control Operator', 2),
    ),
}

AREA_LABELS = {'oceans_near_coastal': 'Oceans or Near Coastal', 'great_lakes_inland': 'Great Lakes and Inland', 'river': 'River',
               'additional': 'Additional', 'towing_vessel': 'Towing Vessel', 'modu': 'MODU'}
ALL_CODES = tuple(code for rows in AREAS.values() for code, _label, _stripes in rows)


def positions_json():
    """The positions of every area for the page (read by static/js/library-ranks.js from #libFlow data-us-deck)."""
    return json.dumps({area: [{'code': c, 'label': label, 'stripes': s} for c, label, s in rows] for area, rows in AREAS.items()},
                      ensure_ascii=False)


def dump_codes(codes):
    return json.dumps(codes) if codes else None


def clean_codes(raw):
    """The exam codes the admin chose (a JSON list from the form), in the order of the positions; None when it is not a list of known codes."""
    try:
        data = json.loads(raw) if raw else []
    except ValueError:
        return None
    if not isinstance(data, list) or any(c not in ALL_CODES for c in data):
        return None
    return [c for c in ALL_CODES if c in data]


def load_codes(value):
    try:
        data = json.loads(value) if value else []
    except ValueError:
        return []
    return [c for c in data if isinstance(c, str)]
