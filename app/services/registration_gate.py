"""Temporary stop for new sign-ups (site maintenance). Existing users are not affected.

Switch: set REGISTRATIONS_PAUSED to False to open registration again.
"""

REGISTRATIONS_PAUSED = False

MAINTENANCE_TITLE = 'Temporary maintenance'
MAINTENANCE_TEXT = ('The site is temporarily under maintenance, so new subscriptions are paused. '
                    'Once normal operation resumes, the site will be open to new subscribers again.')


def is_paused():
    return REGISTRATIONS_PAUSED
