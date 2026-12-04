import os, sys
sys.path.insert(0, '/testbed')
sys.path.insert(0, '/testbed/tests')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tests.test_sqlite')
from tests import runtests
from django.conf import settings
from django.test.utils import get_runner, CaptureQueriesContext
from django.db import connection

runtests.setup(0, ['delete'], 0)
TestRunner = get_runner(settings)
runner = TestRunner(verbosity=0, interactive=False, keepdb=False)
old_config = runner.setup_databases()
try:
    from delete.models import Base
    b = Base.objects.create()
    with CaptureQueriesContext(connection) as ctx:
        result = b.delete()
    print({'query_count': len(ctx), 'queries': [q['sql'] for q in ctx.captured_queries], 'after': b.pk, 'result': result})
finally:
    runner.teardown_databases(old_config)
