from datetime import datetime
import django.core.cache.backends.db as dbmod
from django.core.cache.backends.db import DatabaseCache

class Ops:
    def quote_name(self, name):
        return name
    def adapt_datetimefield_value(self, value):
        return value
    def cache_key_culling_sql(self):
        return 'SELECT cache_key FROM %s ORDER BY cache_key LIMIT 1 OFFSET %%s'

class Conn:
    ops = Ops()

class Cursor:
    def __init__(self):
        self.executed = []
        self._fetches = [(2,), None]
    def execute(self, sql, params=None):
        self.executed.append((sql, params))
    def fetchone(self):
        return self._fetches.pop(0)

class Conns:
    def __getitem__(self, db):
        return Conn()

orig = dbmod.connections
try:
    dbmod.connections = Conns()
    cache = DatabaseCache('cache_table', {'max_entries': 1, 'cull_frequency': 3})
    cur = Cursor()
    cache._cull('default', cur, datetime.utcnow())
    print('no exception')
    print('executed:', cur.executed)
finally:
    dbmod.connections = orig
