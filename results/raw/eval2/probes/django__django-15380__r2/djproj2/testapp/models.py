from django.db import models

class Writer(models.Model):
    name = models.CharField(max_length=200)
    book = models.ForeignKey('otherapp.Book', models.CASCADE, related_name='+')
