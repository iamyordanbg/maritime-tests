"""
app/services/desktop_site.py
============================
The Windows program shows the website itself, not a copy of it:

* online  - its window opens the real pages, signed in with a website session made from the device token
            (open_web_session). The session lives as long as the program is linked (session_guard.py).
* offline - it draws the SAME templates (app/templates) with the same CSS / JavaScript (app/static), which it fetches
            here (site_files), and with the data the pages had at the last connection (offline_context).

Everything is read from the live templates, routes and view functions, so a change of the website is a change of the program.
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path

from flask import current_app, flash, jsonify, redirect, request, session, url_for
from werkzeug.utils import safe_join

from app.extensions import db
from app.models.result import TestResult
from app.models.test import Test
from app.services.department_access import is_door, library_door
from app.services.desktop_scope import ProgramScope

# what the pages of a signed-in user are made of
TEMPLATE_DIRS = ('user', 'layouts', 'billing', 'legal')
STATIC_EXT = {'.css', '.js', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico', '.woff', '.woff2'}
SKIP_STATIC = ('admin', 'news_admin', 'email/', 'feed_images/')      # admin panel, e-mail pictures, news pictures


# ---------------------------------------------------------------------------
# Website session of the program's window
# ---------------------------------------------------------------------------

def open_web_session(user, device):
    """This request's cookie becomes a signed-in session of the user. Admin accounts are refused: the program is for students."""
    if user.is_admin:
        return False
    session.clear()
    session['user_id'] = user.id
    session['is_admin'] = False
    session['desktop_device'] = device.id
    session.permanent = True
    return True


# Parts of the website that the program does not have: payments, choosing a plan or a code, account and support
WEBSITE_ONLY = ('/billing', '/activate', '/promo', '/desktop', '/settings/password', '/settings/delete', '/settings/export', '/settings/sign-out-all', '/settings/profile')
WEBSITE_ONLY_END = ('/unlock', '/checkout')


def website_only():
    """before_request: these addresses do not open in the window of the program (they are also hidden: css/program.css)."""
    if not session.get('desktop_device') or not (request.path.startswith(WEBSITE_ONLY) or request.path.endswith(WEBSITE_ONLY_END)):
        return None
    if request.headers.get('Sec-Fetch-Mode') == 'cors' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'error': 'website_only'}), 403
    from app.services.i18n import translate
    flash(translate('Subscriptions and account settings are on the website.'), 'warning')
    return redirect(url_for('dashboard.user_dashboard'))


def solve_state(dash, user):
    """{test id: {'left': attempts, 'runs': Test / Mix runs, 'clean': no mistakes now, 'all': why All Mistakes is closed ('' = open)}} - what the menu of the Library may open."""
    from app.services.all_mistakes import library_state
    every = library_state(user, dash['test_grant_info'])
    return {tid: {'all': every[tid], 'left': info['tests_remaining'], 'runs': dash['mistakes_runs'].get(tid, 0), 'clean': dash['mistakes_clean'].get(tid, False)}
            for tid, info in dash['test_grant_info'].items()}


def library_for_program(user, tests, state):
    """The Library in the program: every test by name; the details only of the tests of the account, which open the four ways to solve.
    waiting: a plan or code still has a test to choose, then the others can be chosen as on the website."""
    from app.utils.grants import waiting_code_grants
    from app.services.dashboard_stats import compute_dashboard_view_data
    scope = ProgramScope(user)
    own = scope.active_test_ids()
    waiting = [g for g in user.active_plan_grants() if not is_door(g) and g.library_test_id is None] + waiting_code_grants(user.id, datetime.utcnow())
    door = library_door(user)          # an open department: its tests are chosen as on the website
    can_pick = any(scope.accepts(g) for g in waiting)
    solve = solve_state(compute_dashboard_view_data(user, scope), user)
    own &= set(solve)
    names = [t if t['id'] in own or can_pick or door else {**t, 'question_count': None} for t in tests]
    return names, {**state, 'program': True, 'is_premium': True, 'selected_test_ids': sorted(own), 'has_unassigned_plan_grant': can_pick,
                   'door': door, 'solve': solve}


def library_names():
    """The names for the search of the Library without internet."""
    rows = Test.query.with_entities(Test.id, Test.title, Test.category).order_by(Test.category, Test.level).all()
    return [{'id': i, 'title': t, 'category': c} for i, t, c in rows]


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def _roots():
    app_dir = Path(current_app.root_path)
    return {'templates': app_dir / 'templates', 'static': Path(current_app.static_folder)}


def _wanted(root_name, rel):
    if root_name == 'templates':
        return rel.endswith('.html') and ('/' not in rel or rel.split('/')[0] in TEMPLATE_DIRS) and 'admin' not in rel
    return Path(rel).suffix.lower() in STATIC_EXT and not any(rel.startswith(s) or rel.split('/', 1)[-1].startswith(s) for s in SKIP_STATIC)


_hashes = {}


def _file_hash(path, stat):
    key = str(path)
    known = _hashes.get(key)
    if not known or known[0] != (stat.st_mtime_ns, stat.st_size):
        known = _hashes[key] = ((stat.st_mtime_ns, stat.st_size), hashlib.sha256(path.read_bytes()).hexdigest())
    return known[1]


def site_files():
    """[{path, size, sha256, v}] - v is the ?v= number static_url() gives the file."""
    out = []
    for name, root in _roots().items():
        for p in sorted(root.rglob('*')):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and _wanted(name, rel):
                st = p.stat()
                out.append({'path': f'{name}/{rel}', 'size': st.st_size, 'sha256': _file_hash(p, st), 'v': int(st.st_mtime)})
    return out


def files_version(files):
    return hashlib.sha256(''.join(f['path'] + f['sha256'] for f in files).encode()).hexdigest()[:16]


def site_file_path(name):
    root_name, _, rel = name.partition('/')
    root = _roots().get(root_name)
    full = safe_join(str(root), rel) if root and rel else None
    if not full or not Path(full).is_file():
        return None
    return full if _wanted(root_name, Path(full).relative_to(root).as_posix()) else None


# ---------------------------------------------------------------------------
# Data of the pages. Dates and decimals are tagged, because a template prints them differently in JavaScript:
# {'$date': ISO} and {'$float': '100.0'}.
# ---------------------------------------------------------------------------

def _pack(value):
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return {'$float': repr(value)}
    if isinstance(value, datetime):
        return {'$date': value.strftime('%Y-%m-%dT%H:%M:%S')}
    if isinstance(value, dict):
        return {str(k): _pack(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_pack(v) for v in value]
    if isinstance(value, Test):
        return _pack({'id': value.id, 'title': value.title, 'level': value.level, 'category': value.category,
                      'administration': value.administration, 'question_count': value.question_count})
    if hasattr(value, 'activated_at'):       # a plan / code: the cards carry it, the templates do not print it
        return _pack({'id': value.id, 'activated_at': value.activated_at, 'expires_at': value.expires_at})
    raise TypeError(f'offline page data: {type(value).__name__} has no rule in desktop_site._pack')


def _user_view(user):
    names = ('id', 'email', 'firstname', 'lastname', 'name', 'nick', 'avatar_version', 'notif_subscription', 'plan')
    return {'is_admin': False, **{n: getattr(user, n) for n in names}}


def _urls():
    """{endpoint: rule} of the pages, so {{ url_for(...) }} gives the same addresses."""
    return {r.endpoint: r.rule for r in current_app.url_map.iter_rules() if not r.endpoint.startswith('admin')}


def _result_rows(user, scope):
    """The visible results (same rule as /history) with what is needed to open their review."""
    from app.services.dashboard_stats import get_history_page
    items = {i['result_id']: i for i in get_history_page(user, 0, 10 ** 6, scope)['items']}
    seq = {rid: n + 1 for n, (rid,) in enumerate(TestResult.query.filter_by(user_id=user.id)
                                                 .order_by(TestResult.taken_at.asc()).with_entities(TestResult.id).all())}
    rows = []
    for r in TestResult.query.filter_by(user_id=user.id).order_by(TestResult.taken_at.desc()).all():
        if r.id in items:
            rows.append({'id': r.id, 'test': r.test, 'test_id': r.test_id, 'score': r.score, 'total': r.total, 'percent': r.percent,
                         'passed': r.passed, 'test_type': r.test_type, 'revealed': bool(r.revealed), 'taken_at': r.taken_at, 'display_id': r.display_id,
                         'review_seq': seq[r.id], 'answers': json.loads(r.answers_json or '{}'),
                         'question_ids': json.loads(r.question_ids_json or '[]'), 'api_item': items[r.id]})
    return rows


def _all_mistakes(user, scope):
    """The rows of the All Mistakes page, each with the questions and the rules needed to go on without internet."""
    from app.services import all_mistakes as am
    ents = am.entitlements(user)
    rows = []
    for row in am.summary(user, scope=scope):
        test, ent = row['test'], ents[row['test'].id]
        rows.append({**row, 'wrong_ids': sorted(am.mistakes_of(user.id, test, ent)), 'excluded': sorted(am.excluded_ids(user.id, test.id)),
                     'start': ent['start'], 'sub_end': ent['sub_end'], 'extra': bool(ent.get('extra'))})
    return {'rows': rows, 'unlock_types': am.UNLOCK_TEST_TYPES}


def _globals(user):
    """What every page gets from the context processors and Jinja globals (app/__init__.py)."""
    from app.services.reading_defaults import DEFAULT_THEME, selectable_theme
    ctx = {}
    for fn in current_app.template_context_processors[None]:
        ctx.update(fn())
    ctx['user_pref_theme'] = selectable_theme(user.pref_theme) if user.pref_theme else DEFAULT_THEME      # that processor reads the website session
    keep = ('menu_news_conventions', 'dashboard_news_card', 'cf_beacon_token', 'site_name', 'site_short_name', 'device_policy_notice',
            'free_plan_days', 'turnstile_site_key', 'recaptcha_site_key', 'plans', 'free_plan', 'simulator_summary',
            'simulator_summary_bg', 'user_pref_theme')
    env = current_app.jinja_env.globals
    return {**{k: ctx[k] for k in keep}, 'in_program': True, 'maintenance_title': env['maintenance_title'], 'maintenance_text': env['maintenance_text'],
            'registrations_paused': env['registrations_paused'](), 'administrations': env['administrations'],
            'administration_codes': env['administration_codes'](),
            'config': {'INACTIVITY_TIMEOUT_MINUTES': current_app.config['INACTIVITY_TIMEOUT_MINUTES'],
                       'DEPLOYED_COMMIT': current_app.config.get('DEPLOYED_COMMIT', 'unknown')}}


def offline_context(user):
    from app.services.dashboard_stats import compute_dashboard_view_data
    from app.services.reading_defaults import default_preferences
    from app.services.i18n import current_lang
    from app.services.i18n_bg import BG
    from app.services.i18n_bg_js import BG_JS
    from app.services.all_mistakes import TEST_TYPE_LABELS
    from app.services.review_access import review_locked
    from app.utils.codes import free_code
    scope = ProgramScope(user)
    dash = compute_dashboard_view_data(user, scope)
    dash.pop('refreshed')
    dash['library_refreshed'] = False
    dash.pop('user')
    db.session.commit()
    data = _pack({
        'lang': current_lang(), 'urls': _urls(), 'globals': _globals(user), 'user': _user_view(user),
        'dashboard': dash, 'results': _result_rows(user, scope), 'review_locked': review_locked(user),
        'library_names': library_names(), 'type_labels': TEST_TYPE_LABELS, 'free_code': free_code(user.id), 'result_seq': user.lifetime_test_count or 0,
        'all_mistakes': _all_mistakes(user, scope), 'default_preferences': default_preferences(),
    })
    data['texts'] = BG          # {{ _('...') }} - plain dictionaries, sent as they are
    data['js_texts'] = BG_JS
    return data
