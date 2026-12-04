import importlib
import re
import sys

sys.path.insert(0, '/testbed/tests')
sys.path.insert(0, '/testbed')

from django.conf import settings
if not settings.configured:
    import os
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'test_sqlite')

import runtests
runtests.setup(verbosity=0, test_labels=['auth_tests'], parallel=1, start_at=None, start_after=None)

from django.test import override_settings
import django.contrib.auth.forms as auth_forms
from django.contrib.auth import get_user_model


def show(label, html, expected):
    m = re.search(r'maxlength="([^"]+)"', html)
    print(label)
    print('html:', html)
    print('maxlength attr:', m.group(1) if m else None)
    print('expected:', expected)
    print('match:', (m.group(1) if m else None) == str(expected))
    print('---')

# default user model
importlib.reload(auth_forms)
expected = get_user_model()._meta.get_field(get_user_model().USERNAME_FIELD).max_length or 254
show('default', str(auth_forms.AuthenticationForm()['username']), expected)

# custom user model with explicit max_length 255
with override_settings(AUTH_USER_MODEL='auth_tests.CustomEmailField'):
    importlib.reload(auth_forms)
    expected = get_user_model()._meta.get_field(get_user_model().USERNAME_FIELD).max_length or 254
    show('custom-255', str(auth_forms.AuthenticationForm()['username']), expected)

# custom user model with no max_length => fallback 254
with override_settings(AUTH_USER_MODEL='auth_tests.IntegerUsernameUser'):
    importlib.reload(auth_forms)
    expected = get_user_model()._meta.get_field(get_user_model().USERNAME_FIELD).max_length or 254
    show('custom-fallback-254', str(auth_forms.AuthenticationForm()['username']), expected)
