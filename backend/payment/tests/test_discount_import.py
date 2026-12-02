from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from common.testing import make_discount, make_event
from payment.models import PaymentDiscount


class DiscountCsvImportTest(TestCase):
    url = '/admin/payment/paymentdiscount/import-csv/'

    def setUp(self):
        admin = get_user_model().objects.create_superuser('admin', 'admin@example.com', 'pw')
        self.client.force_login(admin)
        self.old, self.latest = make_event(order=10), make_event(order=11)

    def upload(self, text):
        return self.client.post(self.url, {'csv_file': SimpleUploadedFile('codes.csv', text.encode())})

    def test_header_with_event_column(self):
        make_discount(self.latest, code='Existing', percentage=10)
        response = self.upload(
            'code,event,percentage,amount,count\r\n'
            f'baraye_test,{self.old.pk},20,0,999\r\n'
            'Existing,,50,0,1\r\n'
        )
        self.assertEqual(response.status_code, 302)
        created = PaymentDiscount.objects.get(code='baraye_test')
        self.assertEqual((created.event, created.percentage, created.count), (self.old, 20, 999))
        self.assertEqual(PaymentDiscount.objects.get(code='Existing').percentage, 10)

    def test_event_defaults_to_latest_edition(self):
        self.upload('code,percentage\nNoEvent,15\n')
        created = PaymentDiscount.objects.get(code='NoEvent')
        self.assertEqual((created.event, created.count), (self.latest, PaymentDiscount.UNLIMITED))

    def test_bad_row_imports_nothing(self):
        response = self.upload('code,percentage\nGood,10\nBad,lots\n')
        self.assertEqual(response.status_code, 302)
        self.assertFalse(PaymentDiscount.objects.exists())
