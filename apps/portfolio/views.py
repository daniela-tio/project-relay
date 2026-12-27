from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views.generic import FormView, TemplateView, DetailView, CreateView
from django.urls import reverse
from urllib.parse import urlencode
from django.db.models import Count, Q 
from apps.accounts.permissions import RuleRequiredMixin
from apps.portfolio.forms import GiasUploadForm, SchoolForm, TrustForm
from apps.portfolio.gias import run_import
from apps.portfolio.models import GiasImport, School, Trust
from apps.portfolio.services import build_portfolio
from apps.projects.models import Project
from apps.projects.forms import ProjectCustomerForm

OPEN_STATUSES = [Project.Status.PLANNING, Project.Status.ACTIVE, Project.Status.ON_HOLD]
PROJECT_FILTERS = {
    "active": [Project.Status.ACTIVE, Project.Status.ON_HOLD],
    "planned": [Project.Status.PLANNING],
    "delivered": [Project.Status.AWAITING_SIGN_OFF, Project.Status.COMPLETED]
}

def project_filter_context(projects, status_filter):
    counts = {}
    for name, statuses in PROJECT_FILTERS.items():
        counts[name] = projects.filter(status__in=statuses).count()
    counts["all"] = projects.count()

    if status_filter == "all":
        filtered = projects
    elif status_filter in PROJECT_FILTERS:
        filtered = projects.filter(status__in=PROJECT_FILTERS[status_filter])
    else:
        status_filter = "active"
        filtered = projects.filter(status__in=PROJECT_FILTERS["active"])

    return {
        "projects": filtered,
        "status_filter": status_filter,
        "counts": counts,
        "filters": [
            ("active", "Active", counts["active"]),
            ("planned", "Planned", counts["planned"]),
            ("delivered", "Delivered", counts["delivered"]),
            ("all", "All", counts["all"]),
        ],
    }

class GiasImportView(RuleRequiredMixin, FormView):
    """Import CSV view"""
    permission_rule = "can_manage_portfolio"
    form_class = GiasUploadForm
    template_name = "portfolio/gias_import.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["imports"] = GiasImport.objects.select_related("uploaded_by")[:10]
        return context
    
    def form_valid(self, form):
        if GiasImport.objects.filter(status=GiasImport.Status.RUNNING).exists():
            messages.error(self.request, "An import is already running. Try again later.")
            return redirect("gias_import")

        upload = form.cleaned_data["csv_file"]
        record = run_import(upload, upload.name, self.request.user)
        
        if record.status == GiasImport.Status.SUCCEEDED:
            messages.success(self.request, f"Import finished: {record.rows_read:,} rows read.")
        else:
            messages.error(self.request, record.error_summary)
        return redirect("gias_import")

class SchoolCreateView(RuleRequiredMixin, CreateView):
    """Add school that is not in the GIAS import"""
    
    permission_rule = "can_edit_project_data"
    model = School
    form_class = SchoolForm
    template_name = "portfolio/school_form.html"
    
    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("dfe"):
            initial["dfe_number"] = self.request.GET["dfe"]
        if self.request.GET.get("trust"):
            initial["trust"] = self.request.GET["trust"]
        return initial

    def form_valid(self, form):
        form.instance.is_manual = True
        school = form.save()
        messages.success(self.request, f"{school.name} added.")
        query = urlencode({"school": school.dfe_number})
        return redirect(f"{reverse('project_create')}?{query}")
    
class TrustCreateView(RuleRequiredMixin, CreateView):
    """Add trust that is not in the GIAS import"""
    
    permission_rule = "can_edit_project_data"
    model = Trust
    form_class = TrustForm
    template_name = "portfolio/trust_form.html"
    
    def form_valid(self, form):
        form.instance.is_manual = True
        trust = form.save()
        messages.success(self.request, f"{trust.name} added.")
        query = {"trust": trust.pk}
        if self.request.GET.get("dfe"):
            query["dfe"] = self.request.GET["dfe"]
        return redirect(f"{reverse('school_create')}?{urlencode(query)}")
    
class PortfolioView(LoginRequiredMixin, TemplateView):
    """Display all schools that have a project associated with them"""
    template_name = "portfolio/portfolio.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        rows = build_portfolio(query)

        trust_count = 0
        schools_in_trusts = 0
        standalone_count = 0
        for row in rows:
            if row.trust:
                trust_count += 1
                schools_in_trusts += len(row.children)
            else:
                standalone_count += 1

        context["query"] = query
        context["rows"] = rows
        context["trust_count"] = trust_count
        context["schools_in_trusts"] = schools_in_trusts
        context["standalone_count"] = standalone_count
        context["school_count"] = schools_in_trusts + standalone_count
        context["has_projects"] = Project.objects.exists()
        context["customer_form"] = ProjectCustomerForm()
        return context
    
class TrustDetailView(LoginRequiredMixin, DetailView):
    """A trusts overview with schools and projects."""
    
    template_name = "portfolio/trust_detail.html"
    context_object_name = "trust"
    
    def get_queryset(self):
        return Trust.objects.filter(projects__isnull=False).distinct()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trust = self.object
        projects = trust.projects.select_related("pm").prefetch_related("schools")

        schools = (
            School.objects.filter(projects__trust=trust).distinct()
            .annotate(
                active_count=Count("projects", filter=Q(projects__trust=trust, projects__status=Project.Status.ACTIVE), distinct=True),
                open_count=Count("projects", filter=Q(projects__trust=trust, projects__status__in=OPEN_STATUSES), distinct=True,)
            )
            .order_by("name")
        )

        closed_schools = 0
        for school in schools:
            if school.status == School.Status.CLOSED:
                closed_schools += 1

        context["tab"] = self.request.GET.get("tab", "overview")
        context["schools"] = schools
        context["closed_schools"] = closed_schools
        context["open_schools"] = len(schools) - closed_schools
        context["open_projects"] = projects.filter(status__in=OPEN_STATUSES)[:5]
        context["delivered_projects"] = projects.filter(status__in=PROJECT_FILTERS["delivered"])[:3]
        context.update(project_filter_context(projects, self.request.GET.get("status", "active")))
        context["counts"]["awaiting_sign_off"] = projects.filter(status=Project.Status.AWAITING_SIGN_OFF).count()
        return context
    
class SchoolDetailView(LoginRequiredMixin, DetailView):
    """A schools details and projects."""
    
    template_name = "portfolio/school_detail.html"
    context_object_name = "school"
    
    def get_queryset(self):
        return School.objects.filter(projects__isnull=False).distinct().select_related("trust")
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        projects = self.object.projects.select_related("pm", "trust")
        context["tab"] = self.request.GET.get("tab", "overview")
        context.update(project_filter_context(projects, self.request.GET.get("status", "active")))
        context["open_projects"] = projects.filter(status__in=OPEN_STATUSES)
        return context