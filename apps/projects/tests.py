from datetime import date
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse
from apps.portfolio.models import School, Trust
from apps.projects.models import Project, ProjectSchool, ProjectMember, Milestone, Task, ChecklistItem

User = get_user_model()
PASSWORD = "Test-Pass-123"


class ProjectsTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user("admin", email = "admin@test.com", password = PASSWORD, role = User.Role.ADMINISTRATOR)
        self.pm = User.objects.create_user("pm", email = "pm@test.com", password = PASSWORD, role = User.Role.PROJECT_MANAGER)
        self.tech = User.objects.create_user("tech", email = "tech@test.com", password = PASSWORD, role = User.Role.TECHNICIAN)
        self.other_tech = User.objects.create_user("other", email = "other@test.com", password = "Test-Pass-123", role = User.Role.TECHNICIAN)
        self.trust = Trust.objects.create(name = "Northfield Learning Trust", gias_code = 5102, trust_type = Trust.TrustType.MULTI_ACADEMY)
        self.school = School.objects.create(name = "Oakfield Primary", dfe_number = "8862014", trust = self.trust)
        self.second_school = School.objects.create(name = "Riverside Academy", dfe_number = "8864021", trust = self.trust)
        self.project = Project.objects.create(name = "Wi-Fi Refresh", scope = Project.Scope.SCHOOL, trust = self.trust, pm = self.pm, start_date = date(2027, 1, 4), target_end_date = date(2027, 3, 31)
        )
        ProjectSchool.objects.create(project = self.project, school = self.school)
        ProjectMember.objects.create(project = self.project, user = self.tech, role = ProjectMember.Role.TECH)
        self.task = Task.objects.create(
            project = self.project, school = self.school, title = "Mount APs", start_date = date(2027, 1, 11), due_date = date(2027, 1, 15), where = Task.Where.REMOTE
        )
        self.task.assignees.add(self.tech)

        self.client.force_login(self.pm)

    # Creating a project

    def test_technicians_cannot_create_projects(self):
        self.client.force_login(self.tech)
        response = self.client.get(reverse("project_customer"))
        self.assertEqual(response.status_code, 403)

    def test_single_school_project_is_created(self):
        self.client.post(f"{reverse('project_create')}?school=8864021", {
            "name": "Laptop Rollout", "scope": Project.Scope.SCHOOL, "pm": self.pm.pk, "start_date": "2027-01-11", "target_end_date": "2027-02-01"
        })
        project = Project.objects.get(name = "Laptop Rollout")
        self.assertEqual(project.trust, self.trust)
        self.assertEqual(list(project.schools.all()), [self.second_school])

    def test_trust_wide_project_includes_every_school(self):
        self.client.post(f"{reverse('project_create')}?school=8862014", {
            "name": "Laptop Rollout", "scope": Project.Scope.TRUST_WIDE, "pm": self.pm.pk, "start_date": "2027-01-11", "target_end_date": "2027-02-01"
        })
        project = Project.objects.get(name = "Laptop Rollout")
        self.assertEqual(project.schools.count(), 2)

    def test_end_date_before_start_date_is_refused(self):
        self.client.post(f"{reverse('project_create')}?school=8862014", {
            "name": "Laptop Rollout", "scope": Project.Scope.SCHOOL, "pm": self.pm.pk, "start_date": "2027-02-01", "target_end_date": "2027-01-11"
        })
        self.assertFalse(Project.objects.filter(name = "Laptop Rollout").exists())

    def test_new_project_saves_its_tech_lead(self):
        self.client.post(f"{reverse('project_create')}?school=8862014", {
            "name": "Laptop Rollout", "scope": Project.Scope.SCHOOL, "pm": self.pm.pk, "start_date": "2027-01-11", "target_end_date": "2027-02-01", "tech_lead": self.tech.pk
        })
        project = Project.objects.get(name = "Laptop Rollout")
        self.assertEqual(project.tech_lead, self.tech)

    def test_database_allows_only_one_tech_lead(self):
        ProjectMember.objects.create(project = self.project, user = self.pm, role = ProjectMember.Role.TECH_LEAD)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectMember.objects.create(project = self.project, user = self.other_tech, role = ProjectMember.Role.TECH_LEAD)

    # Project status

    def test_pm_can_change_status(self):
        self.client.post(reverse("project_status", args = [self.project.pk]), {"status": Project.Status.ACTIVE})
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)

    def test_technicians_cannot_change_status(self):
        self.client.force_login(self.tech)
        response = self.client.post(reverse("project_status", args = [self.project.pk]), {"status": Project.Status.ACTIVE})
        self.assertEqual(response.status_code, 403)

    def test_status_cannot_skip_steps(self):
        self.client.post(reverse("project_status", args = [self.project.pk]), {"status": Project.Status.COMPLETED})
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.PLANNING)

    def test_closed_project_cannot_be_edited(self):
        self.project.status = Project.Status.CANCELLED
        self.project.save()
        self.client.post(reverse("project_update", args = [self.project.pk]), {
            "name": "Changed", "pm": self.pm.pk, "start_date": "2027-01-04", "target_end_date": "2027-03-31",
        })
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Wi-Fi Refresh")

    # Milestones and tasks

    def test_milestone_must_be_within_project_dates(self):
        self.client.post(reverse("milestone_create", args = [self.project.pk]), {"name": "Handover", "due_date": "2027-05-01"})
        self.assertFalse(Milestone.objects.exists())

    def test_task_is_created_with_assignee_and_checklist(self):
        self.client.post(reverse("task_create", args = [self.project.pk]), {
            "school": self.school.pk, "title": "Patch switches", "priority": Task.Priority.NORMAL,
            "start_date": "2027-01-18", "due_date": "2027-01-22", "where": Task.Where.REMOTE,
            "assignees": [self.tech.pk],
            "checklist_items-TOTAL_FORMS": "3", "checklist_items-INITIAL_FORMS": "0",
            "checklist_items-0-text": "Label leads"
        })
        task = Task.objects.get(title = "Patch switches")
        self.assertEqual(list(task.assignees.all()), [self.tech])
        self.assertEqual(task.checklist_items.get().text, "Label leads")

    def test_task_must_be_within_project_dates(self):
        self.client.post(reverse("task_create", args = [self.project.pk]), {
            "school": self.school.pk, "title": "Patch switches", "priority": Task.Priority.NORMAL,
            "start_date": "2027-05-03", "due_date": "2027-05-07", "where": Task.Where.REMOTE,
            "checklist_items-TOTAL_FORMS": "0", "checklist_items-INITIAL_FORMS": "0"
        })
        self.assertFalse(Task.objects.filter(title = "Patch switches").exists())

    # Completing tasks

    def test_assigned_tech_can_complete_their_task(self):
        self.client.force_login(self.tech)
        self.client.post(reverse("task_toggle", args = [self.task.pk]))
        self.task.refresh_from_db()
        self.assertTrue(self.task.is_done)

    def test_unassigned_tech_cannot_complete_a_task(self):
        self.client.force_login(self.other_tech)
        response = self.client.post(reverse("task_toggle", args = [self.task.pk]))
        self.assertEqual(response.status_code, 403)
