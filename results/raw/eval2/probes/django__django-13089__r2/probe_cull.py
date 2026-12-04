from django.core.cache.backends.db import DatabaseCache
import django.core.cache.backends.db as dbmod

class Ops:
    def quote_name(self, name):
        return name
    def adapt_datetimefield_value(self, value):
        return value

class Conn:
    ops = Ops()

class Cursor:
    def __init__(self, fetchone_values):
        self.fetchone_values = list(fetchone_values)
        self.executed = []
    def execute(self, sql, params=None):
        self.executed.append((sql, params))
    def fetchone(self):
        if self.fetchone_values:
            return self.fetchone_values.pop(0)
        return None

class Cursors:
    def __init__(self, cursor):
        self.cursor = cursor
    def __getitem__(self, db):
        return Conn()

cache = DatabaseCache('cache_table', {'max_entries': 1, 'cull_frequency': 3})
# Patch connections mapping used by _cull.
orig = dbmod.connections
try:
    dbmod.connections = Cursors(Cursor([None]))
    cur = Cursor([None])
    dbmod.connections = type('M', (), {'__getitem__': lambda self, db: Conn()})()
    # Use custom conn cursor directly by monkeypatching method? Simpler: patch module connections and call with fake cursor.
except Exception as e:
    print('setup error', e)
finally:
    dbmod.connections = orig
