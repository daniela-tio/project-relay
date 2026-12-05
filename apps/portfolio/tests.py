import csv
import io
from datetime import date
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.urls import reverse
from apps.portfolio.gias import REQUIRED_COLUMNS, GiasFileError, load_establishments
from apps.portfolio.models import GiasEstablishment, GiasImport, School, Trust
from apps.portfolio.services import build_portfolio
from apps.projects.models import Project, ProjectSchool

User = get_user_model()
PASSWORD = "Test-Pass-123"

# One row from a GIAS file, used to build test CSVs
GIAS_ROW = {
    "URN": "1946823", "LA (code)": "203", "EstablishmentNumber": "2026",
    "EstablishmentName": "Test Primary School", "EstablishmentStatus (name)": "Open",
    "PhaseOfEducation (name)": "Primary", "Town": "London", "Postcode": "SE10 0BG",
    "Trusts (code)": "5102", "Trusts (name)": "Northfield Learning Trust",
    "TrustSchoolFlag (name)": "Supported by a multi-academy trust",
}


def make_csv(columns = REQUIRED_COLUMNS):
    """Builds a GIAS CSV file in memory containing GIAS_ROW."""
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames = columns, extrasaction = "ignore")
    writer.writeheader()
    writer.writerow(GIAS_ROW)
    return io.BytesIO(text.getvalue().encode("cp1252"))


class PortfolioTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user("admin", email = "admin@test.com", password = PASSWORD, role = User.Role.ADMINISTRATOR)
        self.pm = User.objects.create_user("pm", email = "pm@test.com", password = PASSWORD, role = User.Role.PROJECT_MANAGER)
        self.tech = User.objects.create_user("tech", email = "tech@test.com", password = PASSWORD, role = User.Role.TECHNICIAN)
        self.trust = Trust.objects.create(name = "Northfield Learning Trust", gias_code = 5102, trust_type = Trust.TrustType.MULTI_ACADEMY)
        self.school = School.objects.create(name = "Oakfield Primary", dfe_number = "8862014", trust = self.trust)

    # Database rules

    def test_database_rejects_bad_dfe_number(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                School.objects.create(name = "Bad Number", dfe_number = "886/201")

    def test_database_rejects_duplicate_dfe_number(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                School.objects.create(name = "Duplicate", dfe_number = "8862014")

    # GIAS import

    def test_admin_can_import_a_gias_file(self):
        self.client.force_login(self.admin)
        upload = SimpleUploadedFile("edubasealldata20261107.csv", make_csv().getvalue(), content_type = "text/csv")
        self.client.post(reverse("gias_import"), {"csv_file": upload})
        self.assertEqual(GiasImport.objects.get().status, GiasImport.Status.SUCCEEDED)
        self.assertEqual(GiasEstablishment.objects.get().dfe_number, "2032026")

    def test_file_with_missing_column_is_rejected(self):
        columns = [column for column in REQUIRED_COLUMNS if column != "LA (code)"]
        with self.assertRaises(GiasFileError):
            load_establishments(make_csv(columns))

    def test_failed_import_keeps_existing_data(self):
        load_establishments(make_csv())
        with self.assertRaises(GiasFileError):
            load_establishments(make_csv(["URN"]))
        self.assertEqual(GiasEstablishment.objects.count(), 1)

    # Portfolio

    def test_portfolio_only_lists_customers_with_projects(self):
        School.objects.create(name = "No Projects School", dfe_number = "8864021", trust = self.trust)
        project = Project.objects.create(
            name = "Wi-Fi Refresh", scope = Project.Scope.SCHOOL, trust = self.trust, pm = self.pm,
            start_date = date(2027, 1, 4), target_end_date = date(2027, 3, 31),
        )
        ProjectSchool.objects.create(project = project, school = self.school)
        rows = build_portfolio()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].name, "Northfield Learning Trust")
        self.assertEqual([school.name for school in rows[0].schools], ["Oakfield Primary"])