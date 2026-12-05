from datetime import date
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from apps.projects.models import Project 

User = get_user_model()
PASSWORD = "Test-Pass-123"

class AccountsTests(TestCase):
    
    def setUp(self):
        self.admin = User.objects.create_user("admin", email = "admin@test.com", password = PASSWORD, role = User.Role.ADMINISTRATOR)
        self.pm = User.objects.create_user("pm", email = "pm@test.com", password = PASSWORD, role = User.Role.PROJECT_MANAGER)
        self.tech = User.objects.create_user("tech", email = "tech@test.com", password = PASSWORD, role = User.Role.TECHNICIAN)
        self.project = Project.objects.create(
            name = "Wi-Fi Refresh", scope = Project.Scope.SCHOOL, pm = self.pm, start_date = date(2027, 1, 4), target_end_date = date(2027, 3, 29)
        )
        
    # Signing in tests
    
    def test_succesful_sign_in(self):
        response = self.client.post(reverse("sign_in"), {"username": "tech", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))
        
    def test_incorrect_sign_in_is_refused(self):
        response = self.client.post(reverse("sign_in"), {"username": "tech", "password": "Wrong"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        
    # Permission tests
    
    def test_role_have_correct_permissions(self):
        self.assertTrue(self.admin.can_manage_users)
        self.assertFalse(self.pm.can_manage_users)
        self.assertFalse(self.tech.can_manage_users)
        self.assertTrue(self.admin.can_edit_project_data)
        self.assertTrue(self.pm.can_edit_project_data)
        self.assertFalse(self.tech.can_edit_project_data)
        
    def test_signed_out_user_is_redirected_to_sign_in(self):
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, f"{reverse('sign_in')}?next={reverse('home')}")
        
    def test_admins_can_open_user_page(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("user_list"))
        self.assertEqual(response.status_code, 200)
        
    def test_non_admins_cant_open_users_page(self):
        self.client.force_login(self.tech)
        tech_response = self.client.get(reverse("user_list"))
        self.client.force_login(self.pm)
        pm_response = self.client.get(reverse("user_list"))
        self.assertEqual(tech_response.status_code, 403)
        self.assertEqual(pm_response.status_code, 403)
        
    # User management tests
    
    def test_admins_can_create_users(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("user_create"), {
            "username": "newtech", "first_name": "New", "last_name": "Tech", "email": "newtech@test.com", "role": User.Role.TECHNICIAN,
            "password1": PASSWORD, "password2": PASSWORD
        })
        self.assertRedirects(response, reverse("user_list"))
        self.assertTrue(User.objects.filter(username = "newtech").exists())
        
    def test_last_admin_cannot_be_demoted(self):
        superuser = User.objects.create_superuser("super", email = "super@test.com", password = PASSWORD)
        self.client.force_login(superuser)
        self.client.post(reverse("user_update", args = [self.admin.pk]), {
            "email": self.admin.email, "role": User.Role.TECHNICIAN, "is_active": "on"
        })
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.ADMINISTRATOR)
        
    def test_admin_cannot_delete_own_account(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("user_delete", args = [self.admin.pk]))
        self.assertTrue(User.objects.filter(pk = self.admin.pk).exists())
        
    def test_user_on_project_cannot_be_deleted(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("user_delete", args = [self.pm.pk]))
        self.assertTrue(User.objects.filter(pk = self.pm.pk).exists())