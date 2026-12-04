"""SEO: robots.txt, sitemap.xml and the public pages of tests and positions (names as the free demo lists them)."""
from flask import Blueprint, Response, abort, current_app, redirect, render_template, request, send_from_directory

from app.models.test import Test
from app.services import seo
from app.services.tonnage import TONNAGES

seo_bp = Blueprint('seo', __name__)


@seo_bp.route('/favicon.ico')
def favicon():
    return send_from_directory(current_app.static_folder, 'favicon.ico', mimetype='image/x-icon')


@seo_bp.route('/robots.txt')
def robots():
    if not seo.indexing_allowed():
        body = 'User-agent: *\nDisallow: /\n'          # previews and local runs are never indexed
    else:
        lines = ['User-agent: *', 'Allow: /'] + [f'Disallow: {p}' for p in seo.PRIVATE_PREFIXES] + ['', f'Sitemap: {seo.absolute("/sitemap.xml")}']
        body = '\n'.join(lines) + '\n'
    return Response(body, mimetype='text/plain')


@seo_bp.route('/sitemap.xml')
def sitemap():
    paths = list(seo.INDEXABLE_PATHS)
    seen_positions = set()
    for t in seo.indexable_tests():
        paths.append(seo.test_path(t))
        for pid, _name in (seo.positions_for(t) if t.tonnage in TONNAGES else ()):
            key = (seo.category_of(t), pid, t.tonnage)
            if key not in seen_positions:
                seen_positions.add(key)
                paths.append(seo.position_path(*key))
    urls = ''.join(f'<url><loc>{seo.absolute(p)}</loc></url>' for p in paths)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(xml, mimetype='application/xml')


@seo_bp.route('/tests/<slug>')
def test_page(slug):
    head = slug.split('-', 1)[0]
    test = Test.query.get(int(head)) if head.isdigit() else None
    if test is None or not test.question_count:
        abort(404)
    canonical = seo.test_path(test)
    if request.path != canonical:
        return redirect(canonical, code=301)
    positions = seo.positions_for(test) if test.tonnage in TONNAGES else []     # a position card needs a tonnage
    category = seo.category_of(test)
    tonnage_label = TONNAGES.get(test.tonnage)
    related = [t for t in seo.position_tests(category, positions[0][0], test.tonnage) if t.id != test.id][:8] if positions else []
    return render_template('seo/test.html', test=test, positions=positions, department=seo.DEPARTMENT_NAMES[category],
                           tonnage_label=tonnage_label, path=canonical, related=related, seo=seo,
                           description=seo.test_description(test, positions, tonnage_label), category=category,
                           jsonld=seo.test_jsonld(test, positions, tonnage_label, canonical))


@seo_bp.route('/positions/<slug>')
def position_page(slug):
    parsed = seo.parse_position(slug)
    if parsed is None:
        abort(404)
    category, pid, tonnage = parsed
    tests = seo.position_tests(category, pid, tonnage)
    if not tests:
        abort(404)
    name, department, tonnage_label = seo.position_name(category, pid), seo.DEPARTMENT_NAMES[category], TONNAGES[tonnage]
    return render_template('seo/position.html', name=name, department=department, tonnage_label=tonnage_label, tests=tests, seo=seo,
                           path=seo.position_path(category, pid, tonnage),
                           demo_link=seo.demo_link(category=category, position_id=pid, tonnage=tonnage),
                           description=seo.position_description(name, department, tonnage_label, len(tests)))


@seo_bp.after_app_request
def noindex_private_pages(response):
    """Search engines may index only the public pages (and only in production); everything else is marked "noindex"."""
    if request.path.startswith('/static') or request.path in ('/robots.txt', '/sitemap.xml', '/favicon.ico'):
        return response
    if not (seo.indexing_allowed() and seo.is_indexable_path(request.path)) or response.status_code >= 400:
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response
