from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APITestCase, APIClient
from apps.accounts.models import User
from apps.chitfunds.models import ChitFund
from apps.rounds.models import Round
from apps.payments.models import Payment
from apps.rounds.services import close_bidding
from apps.payments.services import apply_late_fees, check_and_debar_member
from apps.core.utils import (
    calculate_monthly_installment,
    calculate_dividend,
    calculate_net_installment,
    calculate_loss,
    calculate_late_fee
)
import datetime
from django.utils import timezone


class BaseTestCase(APITestCase):
    """
    Shared setup and helper methods used by all test classes.
    Creates users, provides auth helpers, and fund lifecycle utilities.
    """
    def setUp(self):
        # Create users with all required fields (email, password, full_name, phone, role)
        self.admin = User.objects.create_user(
            email='admin@test.com', password='Admin@1234',
            full_name='Admin User', phone='1111111111',
            role='SUPER_ADMIN', is_staff=True, is_superuser=True
        )
        self.manager = User.objects.create_user(
            email='manager@test.com', password='Manager@1234',
            full_name='Manager User', phone='2222222222',
            role='MEMBER', is_approved_manager=True
        )
        self.member1 = User.objects.create_user(
            email='member1@test.com', password='Member@1234',
            full_name='Member One', phone='3333333333',
            role='MEMBER'
        )
        self.member2 = User.objects.create_user(
            email='member2@test.com', password='Member@1234',
            full_name='Member Two', phone='4444444444',
            role='MEMBER'
        )
        self.member3 = User.objects.create_user(
            email='member3@test.com', password='Member@1234',
            full_name='Member Three', phone='5555555555',
            role='MEMBER'
        )
        self.plain_user = User.objects.create_user(
            email='plain@test.com', password='Plain@1234',
            full_name='Plain User', phone='6666666666',
            role='MEMBER', is_approved_manager=False
        )
        self.client = APIClient()

    # ── Auth helpers ──────────────────────────────────────────

    def login(self, email, password):
        resp = self.client.post('/api/v1/auth/auth/login/', {'email': email, 'password': password})
        if resp.status_code == 200:
            return resp.data.get('access')
        raise Exception(f"Login failed for {email}: {resp.status_code} - {getattr(resp, 'data', '')}")

    def auth(self, email, password):
        token = self.login(email, password)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)

    def auth_admin(self):
        self.auth('admin@test.com', 'Admin@1234')

    def auth_manager(self):
        self.auth('manager@test.com', 'Manager@1234')

    def clear_auth(self):
        self.client.credentials()

    # ── Fund lifecycle helpers ─────────────────────────────

    def create_fund(self, name):
        """Create a chit fund as the manager. Returns the fund data dict or None."""
        self.auth_manager()
        resp = self.client.post('/api/v1/chitfunds/create/', {
            'name': name,
            'chit_value': 120000,
            'duration_months': 3,
            'number_of_members': 3,
            'monthly_installment': '40000.00',
            'manager_commission_percent': 5.00
        })
        return resp.data['data'] if resp.status_code == 201 else None

    def publish_fund(self, fund_id):
        self.auth_manager()
        return self.client.post(f'/api/v1/chitfunds/{fund_id}/publish/')

    def join_fund(self, fund_id, email):
        self.auth(email, 'Member@1234')
        return self.client.post(f'/api/v1/chitfunds/{fund_id}/join/')

    def start_fund(self, fund_id):
        self.auth_manager()
        return self.client.post(f'/api/v1/chitfunds/{fund_id}/start/')

    def get_round_obj(self, fund_id, round_number=1):
        """Fetch a Round object directly from the ORM (Celery tasks don't run in tests)."""
        return Round.objects.filter(chit_fund_id=fund_id, round_number=round_number).first()

    def setup_active_fund(self):
        """Create, publish, fill, and start a fund. Returns the fund id.
        Also manually creates the first Round since Celery tasks don't run in tests."""
        fund_data = self.create_fund('Test Active Fund')
        self.assertIsNotNone(fund_data, "create_fund returned None – fund creation failed")
        fund_id = fund_data['id']
        self.publish_fund(fund_id)
        self.join_fund(fund_id, 'member1@test.com')
        self.join_fund(fund_id, 'member2@test.com')
        self.join_fund(fund_id, 'member3@test.com')
        self.start_fund(fund_id)
        # Celery task create_round_for_fund.delay() doesn't run in tests,
        # so create the first round manually via the ORM.
        Round.objects.get_or_create(
            chit_fund_id=fund_id,
            round_number=1,
            defaults={'status': 'pending'}
        )
        return fund_id


# ═══════════════════════════════════════════════════════════════
# 1. AUTH TESTS
# ═══════════════════════════════════════════════════════════════

class AuthTests(BaseTestCase):
    def test_register_success(self):
        resp = self.client.post('/api/v1/auth/auth/register/', {
            'email': 'new@test.com',
            'password': 'Password@123',
            'full_name': 'New User',
            'phone': '9999999999',
        })
        self.assertEqual(resp.status_code, 201)

    def test_register_duplicate_email(self):
        resp = self.client.post('/api/v1/auth/auth/register/', {
            'email': 'member1@test.com',
            'password': 'Password@123',
            'full_name': 'Dup User',
            'phone': '8888888888',
        })
        self.assertEqual(resp.status_code, 400)

    def test_register_weak_password(self):
        resp = self.client.post('/api/v1/auth/auth/register/', {
            'email': 'test2@test.com',
            'password': '123',
            'full_name': 'Weak User',
            'phone': '7777777777',
        })
        self.assertEqual(resp.status_code, 400)

    def test_login_success(self):
        resp = self.client.post('/api/v1/auth/auth/login/', {
            'email': 'admin@test.com',
            'password': 'Admin@1234',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)

    def test_login_wrong_password(self):
        resp = self.client.post('/api/v1/auth/auth/login/', {
            'email': 'admin@test.com',
            'password': 'wrong',
        })
        self.assertEqual(resp.status_code, 401)

    def test_login_nonexistent_email(self):
        resp = self.client.post('/api/v1/auth/auth/login/', {
            'email': 'ghost@test.com',
            'password': 'Pass@123',
        })
        self.assertEqual(resp.status_code, 401)

    def test_get_me_authenticated(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.get('/api/v1/auth/auth/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['data']['email'], 'member1@test.com')

    def test_get_me_unauthenticated(self):
        self.clear_auth()
        resp = self.client.get('/api/v1/auth/auth/me/')
        self.assertEqual(resp.status_code, 401)

    def test_token_refresh(self):
        resp_login = self.client.post('/api/v1/auth/auth/login/', {
            'email': 'member1@test.com',
            'password': 'Member@1234',
        })
        refresh = resp_login.data.get('refresh')
        resp = self.client.post('/api/v1/auth/auth/refresh/', {'refresh': refresh})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('access', resp.data)

    def test_logout_returns_success(self):
        """LogoutView returns 200 on valid request (token blacklisting is optional)."""
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post('/api/v1/auth/auth/logout/')
        self.assertEqual(resp.status_code, 200)

    def test_deactivate_user_by_admin(self):
        self.auth_admin()
        resp = self.client.post(f'/api/v1/auth/users/{self.member1.id}/deactivate/')
        self.assertEqual(resp.status_code, 200)
        self.member1.refresh_from_db()
        self.assertFalse(self.member1.is_active)

    def test_deactivate_user_admin_can_deactivate(self):
        """Admin can deactivate any user."""
        self.auth_admin()
        resp = self.client.post(f'/api/v1/auth/users/{self.member2.id}/deactivate/')
        self.assertEqual(resp.status_code, 200)
        self.member2.refresh_from_db()
        self.assertFalse(self.member2.is_active)


# ═══════════════════════════════════════════════════════════════
# 2. CHITFUND LIFECYCLE TESTS
# ═══════════════════════════════════════════════════════════════

class ChitFundLifecycleTests(BaseTestCase):
    def test_create_fund_by_manager(self):
        self.auth_manager()
        resp = self.client.post('/api/v1/chitfunds/create/', {
            'name': 'Test Fund',
            'chit_value': 120000,
            'duration_months': 3,
            'number_of_members': 3,
            'monthly_installment': '40000.00',
            'manager_commission_percent': 5.00,
        })
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['data']['status'], 'draft')

    def test_create_fund_by_plain_member_denied(self):
        self.auth('plain@test.com', 'Plain@1234')
        resp = self.client.post('/api/v1/chitfunds/create/', {
            'name': 'Test Fund',
            'chit_value': 120000,
            'duration_months': 3,
            'number_of_members': 3,
            'monthly_installment': '40000.00',
            'manager_commission_percent': 5.00,
        })
        self.assertEqual(resp.status_code, 403)

    def test_create_fund_missing_fields(self):
        self.auth_manager()
        resp = self.client.post('/api/v1/chitfunds/create/', {'name': 'Test'})
        self.assertEqual(resp.status_code, 400)

    def test_fund_draft_to_open(self):
        fund = self.create_fund('Test Draft To Open')
        self.publish_fund(fund['id'])
        resp = self.client.get(f"/api/v1/chitfunds/{fund['id']}/")
        self.assertEqual(resp.data['data']['status'], 'open')

    def test_publish_already_open_fund_fails(self):
        fund = self.create_fund('Test Double Publish')
        self.publish_fund(fund['id'])
        resp = self.publish_fund(fund['id'])
        self.assertEqual(resp.status_code, 400)

    def test_member_joins_open_fund(self):
        fund = self.create_fund('Test Join')
        self.publish_fund(fund['id'])
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/chitfunds/{fund['id']}/join/")
        self.assertEqual(resp.status_code, 201)

    def test_member_cannot_join_draft_fund(self):
        fund = self.create_fund('Test Join Draft')
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/chitfunds/{fund['id']}/join/")
        self.assertEqual(resp.status_code, 400)

    def test_member_cannot_join_twice(self):
        fund = self.create_fund('Test Join Twice')
        self.publish_fund(fund['id'])
        self.join_fund(fund['id'], 'member1@test.com')
        resp = self.join_fund(fund['id'], 'member1@test.com')
        self.assertEqual(resp.status_code, 400)

    def test_fund_starts_when_full(self):
        fund_id = self.setup_active_fund()
        self.auth_manager()
        resp = self.client.get(f"/api/v1/chitfunds/{fund_id}/")
        self.assertEqual(resp.data['data']['status'], 'active')

    def test_fund_cannot_start_without_full_membership(self):
        fund = self.create_fund('Test Premature Start')
        self.publish_fund(fund['id'])
        self.join_fund(fund['id'], 'member1@test.com')
        resp = self.start_fund(fund['id'])
        self.assertEqual(resp.status_code, 400)

    def test_admin_can_cancel_active_fund(self):
        fund_id = self.setup_active_fund()
        self.auth_admin()
        resp = self.client.post(f"/api/v1/chitfunds/{fund_id}/cancel/")
        self.assertEqual(resp.status_code, 200)

    def test_manager_cannot_cancel_fund(self):
        fund_id = self.setup_active_fund()
        self.auth_manager()
        resp = self.client.post(f"/api/v1/chitfunds/{fund_id}/cancel/")
        self.assertEqual(resp.status_code, 403)

    def test_remove_member_from_open_fund(self):
        fund = self.create_fund('Test Remove Member')
        self.publish_fund(fund['id'])
        self.join_fund(fund['id'], 'member1@test.com')
        self.auth_manager()
        resp = self.client.delete(f"/api/v1/chitfunds/{fund['id']}/members/{self.member1.id}/")
        self.assertEqual(resp.status_code, 200)

    def test_remove_member_from_active_fund_denied(self):
        fund_id = self.setup_active_fund()
        self.auth_manager()
        resp = self.client.delete(f"/api/v1/chitfunds/{fund_id}/members/{self.member1.id}/")
        self.assertEqual(resp.status_code, 400)


# ═══════════════════════════════════════════════════════════════
# 3. ROUND LIFECYCLE TESTS
# ═══════════════════════════════════════════════════════════════

class RoundLifecycleTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()
        self.round_obj = self.get_round_obj(self.fund_id)
        self.assertIsNotNone(self.round_obj, "get_round_obj returned None")
        self.round_id = self.round_obj.id

    def test_round_created_on_fund_start(self):
        self.assertIsNotNone(self.round_obj)
        self.assertEqual(self.round_obj.round_number, 1)
        self.assertEqual(self.round_obj.status, 'pending')

    def test_activate_round_by_manager(self):
        self.auth_manager()
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['data']['status'], 'active')

    def test_activate_round_by_member_denied(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        self.assertEqual(resp.status_code, 403)

    def test_open_bidding_starts_timer(self):
        self.auth_manager()
        self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/open-bidding/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['data']['status'], 'bidding')
        self.assertIsNotNone(resp.data['data']['timer_expires_at'])

    def test_cannot_open_bidding_on_pending_round(self):
        self.auth_manager()
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/open-bidding/")
        self.assertEqual(resp.status_code, 400)


# ═══════════════════════════════════════════════════════════════
# 4. BIDDING TESTS
# ═══════════════════════════════════════════════════════════════

class BiddingTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()
        self.round_obj = self.get_round_obj(self.fund_id)
        self.assertIsNotNone(self.round_obj, "get_round_obj returned None")
        self.round_id = self.round_obj.id
        # Activate and open bidding
        self.auth_manager()
        self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        self.client.post(f"/api/v1/rounds/{self.round_id}/open-bidding/")

    def test_member_can_place_bid(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 90000})
        self.assertEqual(resp.status_code, 201)

    def test_bid_must_be_positive(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 0.00})
        self.assertEqual(resp.status_code, 400)

    def test_bid_cannot_exceed_chit_value(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 150000})
        self.assertEqual(resp.status_code, 400)

    def test_member_cannot_bid_twice_in_same_round(self):
        self.auth('member1@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 90000})
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 85000})
        self.assertEqual(resp.status_code, 400)

    def test_unauthenticated_cannot_bid(self):
        self.clear_auth()
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 90000})
        self.assertEqual(resp.status_code, 401)

    def test_debarred_member_cannot_bid(self):
        self.member1.is_debarred = True
        self.member1.save()
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 90000})
        self.assertEqual(resp.status_code, 403)

    def test_cannot_bid_on_pending_round(self):
        """Create a second fund and try to bid on its pending (not-yet-bidding) round."""
        new_fund_id = self.setup_active_fund()
        new_round = self.get_round_obj(new_fund_id)
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{new_round.id}/bid/", {'amount': 90000})
        self.assertEqual(resp.status_code, 400)

    def test_lowest_bid_wins_on_close(self):
        self.auth('member1@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 90000})
        self.auth('member2@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 80000})

        close_bidding(self.round_id)
        rd = Round.objects.get(id=self.round_id)
        self.assertEqual(rd.winner.email, 'member2@test.com')
        self.assertEqual(rd.winning_bid_amount, Decimal('80000.00'))

    def test_lucky_draw_on_no_bids(self):
        close_bidding(self.round_id)
        rd = Round.objects.get(id=self.round_id)
        self.assertEqual(rd.status, 'completed')
        self.assertIsNotNone(rd.winner)

    def test_winner_cannot_bid_again_in_future_round(self):
        self.auth('member1@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 80000})
        close_bidding(self.round_id)

        # close_bidding creates next round via Celery which doesn't run in tests,
        # so create round 2 manually via ORM
        Round.objects.get_or_create(
            chit_fund_id=self.fund_id,
            round_number=2,
            defaults={'status': 'pending'}
        )
        round2 = self.get_round_obj(self.fund_id, round_number=2)
        r2_id = round2.id

        self.auth_manager()
        self.client.post(f"/api/v1/rounds/{r2_id}/activate/")
        self.client.post(f"/api/v1/rounds/{r2_id}/open-bidding/")

        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{r2_id}/bid/", {'amount': 90000})
        self.assertEqual(resp.status_code, 400)


# ═══════════════════════════════════════════════════════════════
# 5. PAYMENT TESTS
# ═══════════════════════════════════════════════════════════════

class PaymentTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()
        self.round_obj = self.get_round_obj(self.fund_id)
        self.assertIsNotNone(self.round_obj, "get_round_obj returned None")
        self.round_id = self.round_obj.id
        # Activate → Open bidding → Place bid → Close bidding (creates payments)
        self.auth_manager()
        self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        self.client.post(f"/api/v1/rounds/{self.round_id}/open-bidding/")
        self.auth('member1@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 96000})
        close_bidding(self.round_id)

    def test_payments_created_after_round_close(self):
        count = Payment.objects.filter(round_id=self.round_id).count()
        self.assertEqual(count, 3)

    def test_winner_gets_payout_payment(self):
        pymt = Payment.objects.filter(member=self.member1, payment_type='winner_payout').first()
        self.assertIsNotNone(pymt)
        self.assertEqual(pymt.amount, Decimal('96000.00'))

    def test_non_winner_gets_installment_payment(self):
        pymt = Payment.objects.filter(member=self.member2, payment_type='installment').first()
        self.assertIsNotNone(pymt)
        self.assertTrue(pymt.amount > 0)

    def test_mark_payment_paid_by_manager(self):
        pymt = Payment.objects.filter(round_id=self.round_id, payment_type='installment').first()
        self.auth_manager()
        resp = self.client.patch(f"/api/v1/payments/{pymt.id}/mark-paid/")
        self.assertEqual(resp.status_code, 200)
        pymt.refresh_from_db()
        self.assertEqual(pymt.status, 'paid')

    def test_mark_payment_paid_by_member_denied(self):
        pymt = Payment.objects.filter(round_id=self.round_id, payment_type='installment').first()
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.patch(f"/api/v1/payments/{pymt.id}/mark-paid/")
        self.assertEqual(resp.status_code, 403)

    def test_cannot_mark_already_paid_payment(self):
        pymt = Payment.objects.filter(round_id=self.round_id, payment_type='installment').first()
        pymt.status = 'paid'
        pymt.save()
        self.auth_manager()
        resp = self.client.patch(f"/api/v1/payments/{pymt.id}/mark-paid/")
        self.assertEqual(resp.status_code, 400)

    def test_payment_list_filtered_by_status(self):
        self.auth_manager()
        resp = self.client.get('/api/v1/payments/?status=pending')
        self.assertEqual(resp.status_code, 200)
        data = resp.data.get('data', resp.data)
        results = data.get('results', data) if isinstance(data, dict) else data
        for p in results:
            self.assertEqual(p['status'], 'pending')


# ═══════════════════════════════════════════════════════════════
# 6. LATE FEE & DEBARMENT TESTS
# ═══════════════════════════════════════════════════════════════

class LateFeeDebarmentTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()
        self.round_obj = self.get_round_obj(self.fund_id)
        self.assertIsNotNone(self.round_obj, "get_round_obj returned None")
        self.round_id = self.round_obj.id
        self.auth_manager()
        self.client.post(f"/api/v1/rounds/{self.round_id}/activate/")
        self.client.post(f"/api/v1/rounds/{self.round_id}/open-bidding/")
        self.auth('member1@test.com', 'Member@1234')
        self.client.post(f"/api/v1/rounds/{self.round_id}/bid/", {'amount': 96000})
        close_bidding(self.round_id)

    def test_late_fee_applied_to_overdue_payment(self):
        pymt = Payment.objects.filter(member=self.member2, payment_type='installment').first()
        pymt.due_date = timezone.now().date() - datetime.timedelta(days=1)
        pymt.save()
        apply_late_fees(pymt.id)
        pymt.refresh_from_db()
        self.assertTrue(pymt.late_fee > 0)
        self.assertEqual(pymt.status, 'overdue')
        self.assertEqual(pymt.total_due, pymt.amount + pymt.late_fee)

    def test_debarment_triggered_at_threshold(self):
        # Create separate rounds to satisfy UNIQUE(round, member, payment_type) constraint
        for i in range(3):
            fake_round = Round.objects.create(
                chit_fund_id=self.fund_id,
                round_number=10 + i,  # high numbers to avoid conflicts
                status='completed',
            )
            Payment.objects.create(
                member=self.member2,
                chit_fund_id=self.fund_id,
                round=fake_round,
                payment_type='installment',
                amount=10000,
                total_due=10000,
                status='overdue',
                due_date=timezone.now().date() - datetime.timedelta(days=1)
            )
        check_and_debar_member(self.member2.id)
        self.member2.refresh_from_db()
        self.assertTrue(self.member2.is_debarred)

    def test_debarred_user_blocked_from_api(self):
        self.member2.is_debarred = True
        self.member2.save()
        self.auth('member2@test.com', 'Member@1234')
        resp = self.client.get('/api/v1/chitfunds/')
        self.assertEqual(resp.status_code, 403)


# ═══════════════════════════════════════════════════════════════
# 7. ANALYTICS TESTS
# ═══════════════════════════════════════════════════════════════

class AnalyticsTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()

    def test_fund_dashboard_returns_stats(self):
        self.auth_manager()
        resp = self.client.get(f'/api/v1/analytics/funds/{self.fund_id}/dashboard/')
        self.assertEqual(resp.status_code, 200)

    def test_member_summary_returns_stats(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.get(f'/api/v1/analytics/funds/{self.fund_id}/members/{self.member1.id}/summary/')
        self.assertEqual(resp.status_code, 200)

    def test_admin_overview_accessible_by_admin_only(self):
        self.auth_admin()
        resp = self.client.get('/api/v1/analytics/admin/overview/')
        self.assertEqual(resp.status_code, 200)

    def test_admin_overview_denied_for_member(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.get('/api/v1/analytics/admin/overview/')
        self.assertEqual(resp.status_code, 403)

    def test_monthly_trend_returns_list(self):
        self.auth_manager()
        resp = self.client.get(f'/api/v1/analytics/funds/{self.fund_id}/trends/monthly/')
        self.assertEqual(resp.status_code, 200)

    def test_fund_dashboard_invalid_fund_id(self):
        self.auth_manager()
        resp = self.client.get('/api/v1/analytics/funds/00000000-0000-0000-0000-000000000000/dashboard/')
        self.assertEqual(resp.status_code, 404)


# ═══════════════════════════════════════════════════════════════
# 8. ACCESS CONTROL TESTS
# ═══════════════════════════════════════════════════════════════

class AccessControlTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.fund_id = self.setup_active_fund()

    def test_unauthenticated_cannot_list_funds(self):
        self.clear_auth()
        resp = self.client.get('/api/v1/chitfunds/')
        self.assertEqual(resp.status_code, 401)

    def test_unauthenticated_cannot_list_payments(self):
        self.clear_auth()
        resp = self.client.get('/api/v1/payments/')
        self.assertEqual(resp.status_code, 401)

    def test_member_can_list_funds(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.get('/api/v1/chitfunds/')
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_create_fund(self):
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post('/api/v1/chitfunds/create/', {'name': 'Test'})
        self.assertEqual(resp.status_code, 403)

    def test_member_cannot_activate_round(self):
        rnd = self.get_round_obj(self.fund_id)
        self.auth('member1@test.com', 'Member@1234')
        resp = self.client.post(f"/api/v1/rounds/{rnd.id}/activate/")
        self.assertEqual(resp.status_code, 403)

    def test_manager_cannot_cancel_fund(self):
        self.auth_manager()
        resp = self.client.post(f"/api/v1/chitfunds/{self.fund_id}/cancel/")
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_list_funds(self):
        self.auth_admin()
        resp = self.client.get('/api/v1/chitfunds/')
        self.assertEqual(resp.status_code, 200)

    def test_admin_can_list_payments(self):
        self.auth_admin()
        resp = self.client.get('/api/v1/payments/')
        self.assertEqual(resp.status_code, 200)

    def test_admin_can_access_overview(self):
        self.auth_admin()
        resp = self.client.get('/api/v1/analytics/admin/overview/')
        self.assertEqual(resp.status_code, 200)

    def test_admin_can_list_users(self):
        self.auth_admin()
        resp = self.client.get('/api/v1/auth/users/')
        self.assertEqual(resp.status_code, 200)


# ═══════════════════════════════════════════════════════════════
# 9. FINANCIAL MATH TESTS (pure unit tests, no HTTP)
# ═══════════════════════════════════════════════════════════════

class FinancialMathTests(TestCase):
    def test_monthly_installment(self):
        self.assertEqual(calculate_monthly_installment(Decimal('120000.00'), 3), Decimal('40000.00'))

    def test_dividend_calculation(self):
        loss = calculate_loss(Decimal('120000.00'), Decimal('96000.00'))
        self.assertEqual(calculate_dividend(loss, 3), Decimal('8000.00'))

    def test_net_installment(self):
        self.assertEqual(calculate_net_installment(Decimal('40000.00'), Decimal('8000.00')), Decimal('32000.00'))

    def test_late_fee_arithmetic(self):
        self.assertEqual(calculate_late_fee(Decimal('40000.00'), Decimal('2.00')), Decimal('800.00'))


# ═══════════════════════════════════════════════════════════════
# 10. EDGE CASE TESTS
# ═══════════════════════════════════════════════════════════════

class EdgeCaseTests(BaseTestCase):
    def test_invalid_uuid_returns_404(self):
        self.auth_manager()
        resp = self.client.get('/api/v1/chitfunds/not-a-real-uuid/')
        self.assertIn(resp.status_code, [404, 400])

    def test_fund_list_filter_by_status(self):
        self.setup_active_fund()
        self.auth_manager()
        resp = self.client.get('/api/v1/chitfunds/?status=active')
        self.assertEqual(resp.status_code, 200)
        data = resp.data.get('data', resp.data)
        results = data.get('results', data) if isinstance(data, dict) else data
        for fund in results:
            self.assertEqual(fund['status'], 'active')

    def test_payment_ordering_by_due_date(self):
        self.auth_manager()
        resp = self.client.get('/api/v1/payments/?ordering=due_date')
        self.assertEqual(resp.status_code, 200)

    def test_fund_name_required(self):
        self.auth_manager()
        resp = self.client.post('/api/v1/chitfunds/create/', {
            'chit_value': 120000,
            'duration_months': 3,
            'number_of_members': 3,
        })
        self.assertEqual(resp.status_code, 400)

    def test_chit_value_must_be_positive(self):
        self.auth_manager()
        resp = self.client.post('/api/v1/chitfunds/create/', {
            'name': 'Test Negative Value',
            'chit_value': '-100.00',
            'duration_months': 3,
            'number_of_members': 3,
        })
        self.assertEqual(resp.status_code, 400)

    def test_inactive_user_cannot_login(self):
        self.member1.is_active = False
        self.member1.save()
        resp = self.client.post('/api/v1/auth/auth/login/', {
            'email': 'member1@test.com',
            'password': 'Member@1234',
        })
        self.assertEqual(resp.status_code, 401)

    def test_swagger_schema_accessible(self):
        resp = self.client.get('/api/schema/')
        self.assertEqual(resp.status_code, 200)

    def test_swagger_ui_accessible(self):
        resp = self.client.get('/api/docs/')
        self.assertEqual(resp.status_code, 200)
