"""End-to-end API tests for the EPSS AA01 refill workflow."""
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from openpyxl import Workbook
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.masterdata.models import PharmaceuticalItem

User = get_user_model()


class RefillWorkflowTests(TestCase):
    def setUp(self):
        self.officer = User.objects.create_user(
            username='officer', password='Passw0rd!123', role='DEMAND_OFFICER'
        )
        self.manager = User.objects.create_user(
            username='manager', password='Passw0rd!123', role='STORE_MANAGER_LEADER'
        )
        self.item = PharmaceuticalItem.objects.create(
            item_code='AA01-0001',
            description='Paracetamol - 500mg Tablet',
            annual_quantity=Decimal('17200'),
            quarter_quantity=Decimal('4300'),
            amc=Decimal('1433.3333'),
        )
        self.client = APIClient()
        resp = self.client.post('/api/auth/token/', {
            'username': 'officer', 'password': 'Passw0rd!123'
        })
        self.officer_token = resp.data['access']
        resp = self.client.post('/api/auth/token/', {
            'username': 'manager', 'password': 'Passw0rd!123'
        })
        self.manager_token = resp.data['access']

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def _payload(self, **overrides):
        p = {
            'pharmaceutical_item_id': self.item.id,
            'soh': '200',
            'expiry_date': '2028-05-30',
            'refill_quantity': '1000',
            'refill_date': '2026-12-05',
            'recommendation': 'ACCEPT',
            'recommendation_note': 'Requested for stock balancing',
        }
        p.update(overrides)
        return p

    def test_multiple_refills_same_item_same_month_allowed_and_preserved(self):
        self.auth(self.officer_token)
        p1 = self._payload()
        r1 = self.client.post('/api/refills/transactions/', p1, format='json')
        self.assertEqual(r1.status_code, 201, r1.data)
        self.assertEqual(r1.data['status'], 'PENDING')
        self.assertEqual(r1.data['item']['annual_qty'], '17200.0000')

        # Same item, same day, same expiry, different qty -> separate tx (no warning)
        p2 = self._payload(refill_quantity='500', refill_date='2026-12-12')
        r2 = self.client.post('/api/refills/transactions/', p2, format='json')
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertNotEqual(r1.data['transaction_id'], r2.data['transaction_id'])

        # Same item, same day, same expiry, SAME qty -> accidental duplicate warning
        r3 = self.client.post('/api/refills/transactions/', p2, format='json')
        self.assertEqual(r3.status_code, 409)
        self.assertTrue(r3.data['duplicate_warning'])

        # Confirm -> allowed as legitimate repeated transaction
        p2c = dict(p2, confirm_duplicate=True)
        r3 = self.client.post('/api/refills/transactions/', p2c, format='json')
        self.assertEqual(r3.status_code, 201, r3.data)

        # Different expiry date, same item
        p4 = self._payload(expiry_date='2029-01-31', refill_quantity='800', refill_date='2026-12-25')
        r4 = self.client.post('/api/refills/transactions/', p4, format='json')
        self.assertEqual(r4.status_code, 201, r4.data)

        self.assertEqual(self.item.refill_transactions.count(), 4)

    def test_role_permissions(self):
        self.auth(self.officer_token)
        tx = self.client.post('/api/refills/transactions/', self._payload(), format='json').data
        # Officer cannot review
        r = self.client.post(f"/api/refills/transactions/{tx['id']}/review/",
                             {'decision': 'ACCEPTED', 'remark': 'ok'}, format='json')
        self.assertEqual(r.status_code, 403)

        self.auth(self.manager_token)
        # Manager cannot create refill entry
        r = self.client.post('/api/refills/transactions/', self._payload(), format='json')
        self.assertEqual(r.status_code, 403)
        # Manager cannot edit original quantities/expiry
        r = self.client.patch(f"/api/refills/transactions/{tx['id']}/",
                              {'refill_quantity': '9999'}, format='json')
        self.assertEqual(r.status_code, 403)
        # Manager can accept with a remark
        r = self.client.post(f"/api/refills/transactions/{tx['id']}/review/",
                             {'decision': 'ACCEPTED', 'remark': 'Verified against delivery note'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['status'], 'ACCEPTED')
        self.assertEqual(r.data['reviewed_by_username'], 'manager')
        self.assertEqual(r.data['review_records'][0]['remark'], 'Verified against delivery note')

    def test_dashboard_analysis_and_exports(self):
        self.auth(self.officer_token)
        for qty, exp in [('1000', '2028-05-30'), ('500', '2028-05-30'), ('800', '2029-01-31')]:
            r = self.client.post('/api/refills/transactions/',
                                 self._payload(refill_quantity=qty, expiry_date=exp), format='json')
            self.assertEqual(r.status_code, 201, r.data)

        dash = self.client.get('/api/refills/dashboard/?month=2026-12')
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.data['total_refill_transactions'], 3)
        self.assertEqual(Decimal(dash.data['total_quantity_refilled']), Decimal('2300'))
        self.assertEqual(dash.data['distinct_pharmaceutical_items_refilled'], 1)
        self.assertEqual(dash.data['items_with_repeated_refill_transactions'], 1)

        analysis = self.client.get('/api/refills/analysis/?month=2026-12')
        self.assertEqual(analysis.status_code, 200, analysis.data)
        self.assertEqual(len(analysis.data['repeated_refill_analysis']), 1)
        self.assertEqual(analysis.data['repeated_refill_analysis'][0]['number_of_expiry_dates'], 2)
        self.assertEqual(len(analysis.data['individual_transactions']), 3)

        xlsx = self.client.get('/api/refills/reports/xlsx/?month=2026-12')
        self.assertEqual(xlsx.status_code, 200)
        self.assertTrue(xlsx['Content-Type'].endswith('spreadsheetml.sheet'))
        self.assertGreater(len(xlsx.content), 1000)

        pdf = self.client.get('/api/refills/reports/pdf/?month=2026-12')
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF'))

    def test_edit_is_audited_with_old_and_new_values(self):
        self.auth(self.officer_token)
        tx = self.client.post('/api/refills/transactions/', self._payload(), format='json').data
        r = self.client.patch(f"/api/refills/transactions/{tx['id']}/",
                              {'refill_quantity': '900'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        changes = AuditLog.objects.get(action='REFILL_EDITED').details['changes']
        self.assertEqual(list(changes), ['refill_quantity'])
        self.assertEqual(Decimal(changes['refill_quantity']['old']), Decimal('1000'))
        self.assertEqual(Decimal(changes['refill_quantity']['new']), Decimal('900'))

    def test_import_keeps_values_when_column_missing_or_invalid(self):
        admin = User.objects.create_user(username='boss', password='Passw0rd!123', role='ADMIN')
        wb = Workbook()
        wb.active.append(['Description', 'Annual quantity'])
        wb.active.append([self.item.description, 'abc'])
        buf = BytesIO()
        wb.save(buf)
        self.client.force_authenticate(admin)
        upload = SimpleUploadedFile('items.xlsx', buf.getvalue())
        r = self.client.post('/api/master-data/import/', {'file': upload}, format='multipart')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['invalid_values'], 1)
        self.item.refresh_from_db()
        self.assertEqual(self.item.annual_quantity, Decimal('17200'))
        self.assertEqual(self.item.quarter_quantity, Decimal('4300'))
