from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
          
    class Role(models.TextChoices):
        """Project Relay users have one of three roles"""
        ADMINISTRATOR = "admin", "Administrator"
        PROJECT_MANAGER = "pm", "Project Manager"
        TECHNICIAN = "tech", "Technician"
        
    role = models.CharField(
        max_length=10, choices=Role.choices, default=Role.TECHNICIAN
    )
    
    email = models.EmailField(
        unique=True,
        error_messages={"unique": "A user with this email address already exists."}
    )
    
    @classmethod
    def normalize_username(cls, username):
        """usernames are stored and compared in lowercase."""
        return super().normalize_username(username).lower()
    
    @classmethod
    def normalize_email(cls, email):
        """Remove spaces and lower-case emails to catch any duplicates."""
        return email.strip().lower()
    
    def save(self, *args, **kwargs):
        """Lower-case usernames before saving"""
        self.username=self.normalize_username(self.username)
        super().save(*args, **kwargs)
        
    def __str__(self):
        """shows a users full name"""
        return self.get_full_name() or self.username
    
    @property
    def initials(self):
        """Used to show two letters within the avatar"""
        if self.first_name or self.last_name:
            return f"{self.first_name[:1]}{self.last_name[:1]}".upper()
        return self.username[:2].upper()
    
    # Role checks
    @property
    def is_administrator(self):
        return self.is_superuser or self.role == self.Role.ADMINISTRATOR
    
    @property
    def is_project_manager(self):
        return self.role == self.Role.PROJECT_MANAGER
    
    # Permission Rules
    @property
    def can_manage_users(self):
        return self.is_administrator
    
    @property
    def can_manage_portfolio(self):
        return self.is_administrator
    
    @property
    def can_edit_project_data(self):
        return self.is_administrator or self.is_project_manager
    
    