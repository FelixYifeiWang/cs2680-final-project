from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.forms import UserCreationForm
from django.db import connection, models
from django.test import TransactionTestCase


class Probe(TransactionTestCase):
    available_apps = []

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        class Organization(models.Model):
            name = models.CharField(max_length=255)

            class Meta:
                app_label = 'm2m_probe'

        class CustomUser(AbstractBaseUser):
            username = models.CharField(max_length=30, unique=True)
            orgs = models.ManyToManyField(Organization)

            USERNAME_FIELD = 'username'
            REQUIRED_FIELDS = ['orgs']

            class Meta:
                app_label = 'm2m_probe'

        cls.Organization = Organization
        cls.CustomUser = CustomUser

        with connection.schema_editor() as editor:
            editor.create_model(Organization)
            editor.create_model(CustomUser)

    def test_m2m_saved(self):
        class CustomUserCreationForm(UserCreationForm):
            class Meta(UserCreationForm.Meta):
                model = self.CustomUser
                fields = ('username', 'orgs')

        org1 = self.Organization.objects.create(name='Org 1')
        org2 = self.Organization.objects.create(name='Org 2')
        form = CustomUserCreationForm(
            data={
                'username': 'joe',
                'orgs': [str(org1.pk), str(org2.pk)],
                'password1': 'testserver12345',
                'password2': 'testserver12345',
            }
        )
        print('VALID', form.is_valid())
        print('ERRORS', form.errors.as_json())
        try:
            user = form.save()
            print('USER_PK', user.pk)
            print('ORG_COUNT', user.orgs.count())
            print('ORG_IDS', list(user.orgs.order_by('pk').values_list('pk', flat=True)))
        except Exception as e:
            print(type(e).__name__ + ':', e)
            raise
