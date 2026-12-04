import os, sys
sys.path.insert(0, '/testbed')
sys.path.insert(0, '/testbed/tests')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tests.test_sqlite')
from tests import runtests
from django.conf import settings
from django.test.utils import get_runner

runtests.setup(0, ['delete'], 0)
TestRunner = get_runner(settings)
runner = TestRunner(verbosity=0, interactive=False, keepdb=False)
old_config = runner.setup_databases()
try:
    from delete.models import Avatar
    a = Avatar.objects.create(desc='x')
    before = a.pk
    result = a.delete()
    print({'before': before, 'after': a.pk, 'result': result, 'exists': Avatar.objects.filter(pk=before).exists()})
finally:
    runner.teardown_databases(old_config)
