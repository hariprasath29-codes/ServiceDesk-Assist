def user_role_context(request):
    """Add the logged-in user's portal role and dashboard URL name to templates."""
    if not request.user.is_authenticated:
        return {'user_role': None, 'user_dashboard_url': 'portal_hub'}

    user = request.user
    if user.is_superuser or user.is_staff or user.groups.filter(name='ServiceDesk').exists():
        return {'user_role': 'service_desk', 'user_dashboard_url': 'service_portal_dashboard'}
    if user.groups.filter(name='Resolver').exists():
        return {'user_role': 'resolver', 'user_dashboard_url': 'resolver_dashboard'}
    return {'user_role': 'employee', 'user_dashboard_url': 'employee_dashboard'}
