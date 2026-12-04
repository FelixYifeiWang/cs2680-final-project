from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.contenttypes'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    SECRET_KEY='x',
)
import django
django.setup()

from django.db import connection, models

class UniqueByConstraint(models.Model):
    slug = models.CharField(max_length=255)
    title = models.CharField(max_length=100, default='')
    class Meta:
        app_label = 'tests'
        constraints = [models.UniqueConstraint(fields=['slug'], name='ubc_slug_unq')]

class ConditionalUnique(models.Model):
    slug = models.CharField(max_length=255)
    title = models.CharField(max_length=100, default='')
    class Meta:
        app_label = 'tests'
        constraints = [models.UniqueConstraint(fields=['slug'], condition=models.Q(title='x'), name='cond_slug_unq')]

with connection.schema_editor() as editor:
    editor.create_model(UniqueByConstraint)
    editor.create_model(ConditionalUnique)

u1 = UniqueByConstraint.objects.create(slug='s1', title='one')
u2 = UniqueByConstraint.objects.create(slug='s2', title='two')
ConditionalUnique.objects.create(slug='s1', title='one')
ConditionalUnique.objects.create(slug='s2', title='two')

res = UniqueByConstraint.objects.in_bulk(['s1', 's2'], field_name='slug')
print('unique-constraint bulk ok', {k: v.title for k, v in res.items()})

try:
    ConditionalUnique.objects.in_bulk(['s1', 's2'], field_name='slug')
except Exception as e:
    print('conditional-constraint still rejected', type(e).__name__, str(e))
else:
    print('conditional-constraint unexpectedly accepted')
