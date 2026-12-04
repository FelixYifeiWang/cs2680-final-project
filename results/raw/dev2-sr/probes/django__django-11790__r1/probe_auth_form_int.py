import os, sys, textwrap, tempfile
base = tempfile.mkdtemp(prefix='authprobe_')
app = os.path.join(base, 'probeauthint')
os.makedirs(app)
open(os.path.join(app, '__init__.py'), 'w').write('')
open(os.path.join(app, 'models.py'), 'w').write(textwrap.dedent('''
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
class ProbeIntUserManager(BaseUserManager):
    pass
class ProbeIntUser(AbstractBaseUser):
    username = models.IntegerField(unique=True)
    is_active = models.BooleanField(default=True)
    USERNAME_FIELD = 'username'
    objects = ProbeIntUserManager()
'''))

sys.path.insert(0, base)
sys.path.insert(0, '/testbed')
from django.conf import settings
settings.configure(
    SECRET_KEY='x',
    INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','probeauthint'],
    AUTH_USER_MODEL='probeauthint.ProbeIntUser',
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    MIDDLEWARE=[],
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True}],
)
import django
django.setup()
from django.contrib.auth.forms import AuthenticationForm
form = AuthenticationForm()
print('customint HTML:', form['username'])
print('customint attrs:', form.fields['username'].widget.attrs)
print('customint field max_length:', form.fields['username'].max_length)
