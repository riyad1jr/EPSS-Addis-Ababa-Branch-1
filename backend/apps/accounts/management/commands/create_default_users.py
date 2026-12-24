"""Create initial EPSS AA01 operational accounts (change passwords before deployment)."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()

# (username, Role choices value, password, full name)
DEFAULT_ACCOUNTS = [
    ('demand_officer', User.Role.DEMAND_OFFICER, 'Demand@AA01!2026', 'EPSS Demand Officer'),
    ('store_manager', User.Role.STORE_MANAGER_LEADER, 'Manager@AA01!2026', 'EPSS Store Manager Leader'),
    ('admin', User.Role.ADMIN, 'Admin@AA01!2026', 'EPSS System Administrator'),
]


class Command(BaseCommand):
    help = 'Create default Demand Officer, Store Manager Leader and Administrator accounts.'

    def add_arguments(self, parser):
        parser.add_argument('--reset-passwords', action='store_true', help='Reset passwords for existing default users')

    def handle(self, *args, **opts):
        for username, role, password, full_name in DEFAULT_ACCOUNTS:
            user, created = User.objects.get_or_create(username=username)
            is_admin = role == User.Role.ADMIN
            changed = created or opts['reset_passwords'] or user.role != role
            user.role = role
            user.full_name = full_name
            user.is_active = True
            if is_admin:
                user.is_staff = True
                user.is_superuser = True
            if changed:
                user.set_password(password)
            user.save()
            self.stdout.write(f"{'Created/Fixed' if changed else 'Exists       '}: {username} ({user.get_role_display()})")
        self.stdout.write(self.style.WARNING('Change default passwords before production deployment.'))
