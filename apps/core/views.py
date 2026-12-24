from django.shortcuts import render
from django.db import DatabaseError, connection
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from apps.portfolio.views import project_filter_context
from apps.projects.models import Project

def health(request):
    """Report if the app and its database are reachable"""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return HttpResponse("Database not available", status=503, content_type="text/plain")
    return HttpResponse("OK", content_type="text/plain")

@login_required
def home(request):
    """Dashboard: every project in the company, filtered by stage."""
    
    projects = (
        Project.objects.select_related("trust", "pm")
        .prefetch_related("schools")
        .order_by("target_end_date")
    )
    context = project_filter_context(projects, request.GET.get("status", "active"))
    return render(request, "core/home.html", context)