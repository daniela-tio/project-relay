from datetime import date
from unittest import mock
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.urls import reverse
from apps.projects.models import Project 

class CoreTests(TestCase):
         
    def test_health_check_works(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"OK")
        
    def test_health_check_fails_when_db_is_down(self):
        with mock.patch("apps.core.views.connection.cursor", side_effect = OperationalError):
            response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 503)
        
