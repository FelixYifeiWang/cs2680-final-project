from django.db import models

class MyModel2(models.Model):
    renamed_field = models.CharField(max_length=10)
