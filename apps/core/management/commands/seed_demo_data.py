from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.chitfunds.models import ChitFund, ChitFundMembership
from apps.core.utils import calculate_monthly_installment
from decimal import Decimal

class Command(BaseCommand):
    help = 'Seed demo data'

    def handle(self, *args, **kwargs):
        User = get_user_model()
        
        # 1. Super Admin
        admin, created = User.objects.get_or_create(
            email='admin@chitfund.com',
            defaults={
                'full_name': 'System Admin',
                'role': 'SUPER_ADMIN',
                'is_staff': True,
                'is_superuser': True
            }
        )
        if created:
            admin.set_password('Admin@1234')
            admin.save()
            self.stdout.write("Created Super Admin.")

        # 2. Managers
        managers = []
        for i in range(1, 4):
            manager, created = User.objects.get_or_create(
                email=f'manager{i}@chitfund.com',
                defaults={
                    'full_name': f'Demo Manager {i}',
                    'role': 'MEMBER',
                    'is_approved_manager': True
                }
            )
            if created:
                manager.set_password('Manager@1234')
                manager.save()
            managers.append(manager)
        self.stdout.write("Processed 3 Approved Managers.")

        # 3. Members
        members = []
        for i in range(1, 10):
            member, created = User.objects.get_or_create(
                email=f'member{i}@chitfund.com',
                defaults={
                    'full_name': f'Demo Member {i}',
                    'role': 'MEMBER',
                    'phone': f'+1234567890{i}'
                }
            )
            if created:
                member.set_password('Member@1234')
                member.save()
            members.append(member)
        self.stdout.write("Processed 9 Regular Members.")

        # 4. Chit Funds and Memberships
        for i, manager in enumerate(managers):
            fund, created = ChitFund.objects.get_or_create(
                name=f'Demo Fund {i+1}',
                created_by=manager,
                defaults={
                    'chit_value': Decimal('100000.00'),
                    'duration_months': 3,
                    'number_of_members': 3,
                    'manager_commission_percent': Decimal('5.00'),
                    'monthly_installment': calculate_monthly_installment(Decimal('100000.00'), 3),
                    'status': ChitFund.Status.DRAFT
                }
            )
            if created:
                self.stdout.write(f"Created {fund.name}.")
                
                # Manager Membership
                ChitFundMembership.objects.get_or_create(
                    chit_fund=fund,
                    user=manager,
                    role=ChitFundMembership.Role.MANAGER
                )
                
                # Member Memberships (3 per fund)
                start_idx = i * 3
                fund_members = members[start_idx : start_idx + 3]
                
                for mx in fund_members:
                    ChitFundMembership.objects.get_or_create(
                        chit_fund=fund,
                        user=mx,
                        role=ChitFundMembership.Role.MEMBER
                    )

        self.stdout.write(self.style.SUCCESS("Demo data seeding completed safely and successfully!"))
