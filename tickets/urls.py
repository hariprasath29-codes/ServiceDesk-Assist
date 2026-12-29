from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Smart home & Portal Hub
    path('', views.dashboard, name='dashboard'),
    path('portals/', views.portal_hub, name='portal_hub'),
    path('auth/', views.auth_view, name='auth'),
    path('logout/', views.logout_view, name='logout'),

    # 1. Employee Portal
    path('employee/login/', views.employee_login, name='employee_login'),
    path('employee/dashboard/', views.employee_dashboard, name='employee_dashboard'),

    # 2. Service Portal (IT Staff / Service Desk)
    path('service-portal/login/', views.service_portal_login, name='service_portal_login'),
    path('service-portal/dashboard/', views.service_portal_dashboard, name='service_portal_dashboard'),
    path('service-portal/export-csv/', views.export_tickets_csv, name='export_tickets_csv'),

    # 3. Resolver Website
    path('resolver/login/', views.resolver_login, name='resolver_login'),
    path('resolver/dashboard/', views.resolver_dashboard, name='resolver_dashboard'),

    # Forgot Password / Reset Password (Django built-in views)
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='tickets/password_reset_form.html',
            email_template_name='tickets/password_reset_email.txt',
        ),
        name='password_reset',
    ),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='tickets/password_reset_done.html',
        ),
        name='password_reset_done',
    ),
    path(
        'password-reset-confirm/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='tickets/password_reset_confirm.html',
        ),
        name='password_reset_confirm',
    ),
    path(
        'password-reset-complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='tickets/password_reset_complete.html',
        ),
        name='password_reset_complete',
    ),

    # Shared Ticket Views
    path('tickets/create/', views.create_ticket, name='create_ticket'),
    path('tickets/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),
]
