from functools import wraps
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

class RuleRequiredMixin(LoginRequiredMixin):
    """Mixin for class based views. Sets permission_rule to a User property name."""
    
    permission_rule = None
    
    def dispatch(self, request, *args, **kwargs):
        """Checks the user is signed in and has the rule before running a view."""
        if not request.user.is_authenticated:
            return self.handle_no_permission() # Redirects to sign in
        if not getattr(request.user, self.permission_rule, False):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)