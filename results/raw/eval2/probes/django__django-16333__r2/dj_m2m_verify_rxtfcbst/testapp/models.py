
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models

class Organization(models.Model):
    name = models.CharField(max_length=100)

class CustomUser(AbstractBaseUser):
    username = models.CharField(max_length=30, unique=True)
    orgs = models.ManyToManyField(Organization)
    USERNAME_FIELD = 'username'
