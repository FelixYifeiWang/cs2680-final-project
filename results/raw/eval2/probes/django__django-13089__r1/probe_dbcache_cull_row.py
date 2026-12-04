from datetime import datetime
from django.conf import settings
if not settings.configured:
    settings.configure(
        DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
        INSTALLED_APPS=[],
        SECRET_KEY='x',
        USE_TZ=False,
    )
import django
django.setup()
from django.core.cache.backends.db import DatabaseCache

class FakeCursor:
    def __init__(self):
        self.executed = []
        self._fetchone_calls = 0
    def execute(self, sql, params=None):
        self.executed.append((sql, params))
    def fetchone(self):
        self._fetchone_calls += 1
        if self._fetchone_calls == 1:
            return (100,)
        elif self._fetchone_calls == 2:
            return ('first-key',)
        raise AssertionError(f'unexpected fetchone call {self._fetchone_calls}')

cache = DatabaseCache('test_table', {'OPTIONS': {'MAX_ENTRIES': 10, 'CULL_FREQUENCY': 3}})
cur = FakeCursor()
cache._cull('default', cur, datetime(2020, 1, 1))
print('ok')
for item in cur.executed:
    print(item)
