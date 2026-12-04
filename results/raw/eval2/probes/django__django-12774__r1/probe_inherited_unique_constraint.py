from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.contenttypes'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    SECRET_KEY='x',
)
import django
django.setup()

from django.db import connection, models

class Parent(models.Model):
    slug = models.CharField(max_length=255)
    class Meta:
        app_label = 'tests'
        constraints = [models.UniqueConstraint(fields=['slug'], name='parent_slug_unq')]

class Child(Parent):
    extra = models.CharField(max_length=10, default='')
    class Meta:
        app_label = 'tests'

with connection.schema_editor() as editor:
    editor.create_model(Parent)
    editor.create_model(Child)

Child.objects.create(slug='s1', extra='x')
Child.objects.create(slug='s2', extra='y')

try:
    res = Child.objects.in_bulk(['s1','s2'], field_name='slug')
    print('Child in_bulk result keys', sorted(res))
except Exception as e:
    print('Child in_bulk error', type(e).__name__, e)
