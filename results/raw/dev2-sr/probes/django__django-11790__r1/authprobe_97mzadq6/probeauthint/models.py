
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
class ProbeIntUserManager(BaseUserManager):
    pass
class ProbeIntUser(AbstractBaseUser):
    username = models.IntegerField(unique=True)
    is_active = models.BooleanField(default=True)
    USERNAME_FIELD = 'username'
    objects = ProbeIntUserManager()
