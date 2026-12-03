def _get(client, url):
    r = client.get(url)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_cookie_policy_lists_real_storage_only(client):
    html = _get(client, '/cookies')
    for name in ('session', 'did', 'mt_theme', 'mt_show_messages',
                 'sidebarCollapsed', 'pendingPlan', 'libJustSelected'):
        assert f'<code>{name}</code>' in html
    for gone in ('remember_token', '<code>theme</code>', 'Facebook'):
        assert gone not in html
    for third in ('Google', 'Cloudflare', 'Stripe', 'jsDelivr'):
        assert third in html
    assert 'December 2026' in html


def test_privacy_and_terms_use_google_not_facebook(client):
    for url in ('/privacy', '/terms'):
        html = _get(client, url)
        assert 'Facebook' not in html
        assert 'Google' in html
    assert 'Turnstile' in _get(client, '/privacy')
