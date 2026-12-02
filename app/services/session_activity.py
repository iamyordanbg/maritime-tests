"""Inactivity timeout: which requests count as real user activity.

Background polls (badges, usage, keep-alive) are made by the open page itself, so they must never renew the
inactivity timer - otherwise a tab left open would stay signed in forever. They still get the expiry check.
The keep-alive /ping renews the timer only when the browser says the user really did something
(/ping?active=1, sent by base.js only if there was mouse/keyboard/touch/scroll since the last ping).
"""

BACKGROUND_PATHS = frozenset({
    '/ping', '/session-check', '/notifications/unread', '/support/unread',
    '/admin/support/unread', '/api/my-usage',
})


def counts_as_activity(path, args):
    """True if a request with this path/query renews the inactivity timer."""
    if path == '/ping':
        return args.get('active') == '1'
    return path not in BACKGROUND_PATHS
