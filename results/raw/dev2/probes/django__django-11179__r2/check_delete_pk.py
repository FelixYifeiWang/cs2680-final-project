from datetime import datetime, timedelta
from django.test import TestCase

class CheckDeletePk(TestCase):
    def test_pk_cleared_for_fast_delete(self):
        from django.contrib.sessions.models import Session
        s = Session(session_key='abc', session_data='data', expire_date=datetime.now() + timedelta(days=1))
        s.save()
        old_pk = s.pk
        count, details = s.delete()
        print('after-delete-pk', s.pk)
        print('count', count)
        print('details', details)
        self.assertIsNone(s.pk)
        self.assertEqual(count, 1)
        self.assertEqual(details, {'sessions.Session': 1})
        self.assertFalse(Session.objects.filter(pk=old_pk).exists())
