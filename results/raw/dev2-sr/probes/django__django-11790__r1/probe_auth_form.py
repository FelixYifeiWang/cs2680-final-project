import os, sys, textwrap, tempfile, importlib
base = tempfile.mkdtemp(prefix='authprobe_')

# App 1: custom user model with max_length=255 username
app1 = os.path.join(base, 'probeauth255')
os.makedirs(app1)
open(os.path.join(app1, '__init__.py'), 'w').write('')
open(os.path.join(app1, 'models.py'), 'w').write(textwrap.dedent('''
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
class ProbeUserManager(BaseUserManager):
    pass
class ProbeUser(AbstractBaseUser):
    username = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)
    USERNAME_FIELD = 'username'
    objects = ProbeUserManager()
'''))

# App 2: custom user model with IntegerField username (no max_length)
app2 = os.path.join(base, 'probeauthint')
os.makedirs(app2)
open(os.path.join(app2, '__init__.py'), 'w').write('')
open(os.path.join(app2, 'models.py'), 'w').write(textwrap.dedent('''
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

# Probe 1
sys.path.insert(0, base)
sys.path.insert(0, '/testbed')
from django.conf import settings
settings.configure(
    SECRET_KEY='x',
    INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','probeauth255'],
    AUTH_USER_MODEL='probeauth255.ProbeUser',
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    MIDDLEWARE=[],
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True}],
)
import django
django.setup()
from django.contrib.auth.forms import AuthenticationForm
form = AuthenticationForm()
print('custom255 HTML:', form['username'])
print('custom255 attrs:', form.fields['username'].widget.attrs)
print('custom255 field max_length:', form.fields['username'].max_length)
