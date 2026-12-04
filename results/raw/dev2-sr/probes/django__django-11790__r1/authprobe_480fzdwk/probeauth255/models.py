
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
class ProbeUserManager(BaseUserManager):
    pass
class ProbeUser(AbstractBaseUser):
    username = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)
    USERNAME_FIELD = 'username'
    objects = ProbeUserManager()
