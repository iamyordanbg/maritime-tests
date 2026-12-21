"""USCG deck exams of the US library: the positions of every navigation area and which exam modules (Q codes) each exam is made of.

One module (a test, e.g. Q100 Rules of the Road) belongs to many exams, so a test lists ALL the exams it is part of (Test.exam_codes) and the library
shows it under every one of those positions. Single source of truth: the exam pages of the USCG National Maritime Center.
Not covered yet: pages that are not imported (RVR03, the first modules of GLI03 and the Ratings pages), those exams list only the modules known.
"""
import json
import re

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

# exam code -> its modules
EXAM_MODULES = {
    'AT01': ('Q461',),
    'AXS01': ('Q460',),
    'FCP01': ('Q100', 'Q300', 'Q370', 'Q371', 'Q373', 'Q374', 'Q375'),
    'GLI01': ('Q100', 'Q300', 'Q302', 'Q303', 'Q304', 'Q305', 'Q306'),
    'GLI02': ('Q100', 'Q300', 'Q308', 'Q309', 'Q310', 'Q311', 'Q312'),
    'GLI03': ('Q323', 'Q324', 'Q326'),
    'GLI04': ('Q100', 'Q300', 'Q327', 'Q328', 'Q329', 'Q330', 'Q331'),
    'GLI05': ('Q100', 'Q300', 'Q340', 'Q341', 'Q342', 'Q343', 'Q345', 'Q346'),
    'GLI06': ('Q100', 'Q300', 'Q347', 'Q348', 'Q349', 'Q350', 'Q352'),
    'GLI07': ('Q100', 'Q300', 'Q356', 'Q357', 'Q358'),
    'GLI08': ('Q301', 'Q360', 'Q361'),
    'MODU01': ('Q100', 'Q430', 'Q431', 'Q432', 'Q433', 'Q434', 'Q435'),
    'MODU02': ('Q100', 'Q437', 'Q438'),
    'MODU03': ('Q440', 'Q441'),
    'ONC01': ('Q100', 'Q101', 'Q102', 'Q103', 'Q104', 'Q105', 'Q106', 'Q107', 'Q108', 'Q109'),
    'ONC02': ('Q100', 'Q111', 'Q112', 'Q113', 'Q114', 'Q115', 'Q116', 'Q117'),
    'ONC03': ('Q100', 'Q120', 'Q121', 'Q122', 'Q123', 'Q124', 'Q125', 'Q126', 'Q127', 'Q130', 'Q131', 'Q132', 'Q133', 'Q134', 'Q135'),
    'ONC04': ('Q100', 'Q136', 'Q137', 'Q138', 'Q139', 'Q140', 'Q141', 'Q142'),
    'ONC05': ('Q100', 'Q150', 'Q151', 'Q152', 'Q153', 'Q154', 'Q156', 'Q157', 'Q158', 'Q159'),
    'ONC06': ('Q100', 'Q160', 'Q161', 'Q162', 'Q163', 'Q165'),
    'ONC07': ('Q100', 'Q170', 'Q171', 'Q172'),
    'OSV01': ('Q100', 'Q200', 'Q201', 'Q202', 'Q203', 'Q204', 'Q205', 'Q206', 'Q207'),
    'OSV02': ('Q100', 'Q209', 'Q210', 'Q211', 'Q212', 'Q213', 'Q214', 'Q215'),
    'RVR01': ('Q300', 'Q380', 'Q381', 'Q382', 'Q383'),
    'RVR02': ('Q300', 'Q386', 'Q387', 'Q388', 'Q389'),
    'RVR04': ('Q300', 'Q396', 'Q397', 'Q398', 'Q400'),
    'RVR05': ('Q300', 'Q401', 'Q402', 'Q403'),
    'TV01': ('Q100', 'Q410', 'Q411', 'Q412', 'Q413', 'Q414', 'Q415', 'Q416'),
    'TV02': ('Q100', 'Q418', 'Q419', 'Q420', 'Q421'),
    'TV03': ('Q300', 'Q423', 'Q424', 'Q425', 'Q426'),
    'UFV01': ('Q100', 'Q180', 'Q181', 'Q182', 'Q183', 'Q185', 'Q186'),
    'UFV02': ('Q100', 'Q188', 'Q189', 'Q190', 'Q191', 'Q192', 'Q193', 'Q194'),
}

_MODULE_EXAMS = {}
for _exam, _mods in EXAM_MODULES.items():
    for _q in _mods:
        _MODULE_EXAMS.setdefault(_q, []).append(_exam)

_Q_CODE = re.compile(r'^\s*(Q\d{3})(?!\d)')


def positions_json():
    """The positions of every area for the page (read by static/js/library-ranks.js from #libFlow data-us-deck)."""
    return json.dumps({area: [{'code': c, 'label': label, 'stripes': s} for c, label, s in rows] for area, rows in AREAS.items()},
                      ensure_ascii=False)


def exam_codes_for_title(title):
    """The exams a module belongs to, from the Q code a test title starts with ("Q100 Rules of the Road ..."). [] = unknown."""
    m = _Q_CODE.match(title or '')
    return list(_MODULE_EXAMS.get(m.group(1), [])) if m else []


def dump_codes(codes):
    return json.dumps(codes) if codes else None


def load_codes(value):
    try:
        data = json.loads(value) if value else []
    except ValueError:
        return []
    return [c for c in data if isinstance(c, str)]
