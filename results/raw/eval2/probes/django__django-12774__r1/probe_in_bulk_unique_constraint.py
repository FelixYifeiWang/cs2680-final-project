from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.contenttypes'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    SECRET_KEY='x',
)
import django
django.setup()

from django.db import connection, models

class UArticle(models.Model):
    slug = models.CharField(max_length=255)
    headline = models.CharField(max_length=100, default='')

    class Meta:
        app_label = 'tests'
        constraints = [
            models.UniqueConstraint(fields=['slug'], name='uarticle_slug_unq')
        ]

class PArticle(models.Model):
    slug = models.CharField(max_length=255)
    headline = models.CharField(max_length=100, default='')

    class Meta:
        app_label = 'tests'
        constraints = [
            models.UniqueConstraint(fields=['slug'], condition=models.Q(headline='x'), name='part_slug_cond_unq')
        ]

with connection.schema_editor() as editor:
    editor.create_model(UArticle)
    editor.create_model(PArticle)

UArticle.objects.create(slug='a', headline='A')
UArticle.objects.create(slug='b', headline='B')
PArticle.objects.create(slug='a', headline='A')
PArticle.objects.create(slug='b', headline='B')

print('total_unique_constraints UArticle', [c.fields for c in UArticle._meta.total_unique_constraints])
print('total_unique_constraints PArticle', [c.fields for c in PArticle._meta.total_unique_constraints])

for model in [UArticle, PArticle]:
    try:
        res = model.objects.in_bulk(['a', 'b'], field_name='slug')
        print(model.__name__, 'in_bulk result keys', sorted(res))
    except Exception as e:
        print(model.__name__, 'in_bulk error', type(e).__name__, e)
