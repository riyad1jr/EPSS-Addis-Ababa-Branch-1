from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        DEMAND_OFFICER = 'DEMAND_OFFICER', 'Demand Officer'
        STORE_MANAGER_LEADER = 'STORE_MANAGER_LEADER', 'Store Manager Leader'
        ADMIN = 'ADMIN', 'Administrator'

    role = models.CharField(max_length=32, choices=Role.choices, default=Role.DEMAND_OFFICER)
    full_name = models.CharField(max_length=200, blank=True)
    is_active_user = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_demand_officer(self):
        return self.role == self.Role.DEMAND_OFFICER

    @property
    def is_store_manager_leader(self):
        return self.role == self.Role.STORE_MANAGER_LEADER

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser
