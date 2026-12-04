from django.db import models

class Book(models.Model):
    writer = models.ForeignKey('testapp.Writer', models.CASCADE, related_name='+')
    title = models.CharField(max_length=200)
