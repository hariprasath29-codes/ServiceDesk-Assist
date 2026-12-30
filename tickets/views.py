import csv
import os
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone
from .models import Ticket, Comment

VALID_PRIORITIES = {choice[0] for choice in Ticket.PRIORITY_CHOICES}
VALID_STATUSES = {choice[0] for choice in Ticket.STATUS_CHOICES}
ALLOWED_ATTACHMENT_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.pdf'}
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DESCRIPTION_LENGTH = 500
REMEMBER_ME_SECONDS = 60 * 60 * 24 * 14  # 14 days


# ---------- Role Helper Functions ----------

def is_service_desk(user):
    return user.is_superuser or user.is_staff or user.groups.filter(name='ServiceDesk').exists()


def is_resolver(user):
    return user.groups.filter(name='Resolver').exists()


def get_user_role(user):
    if user.is_superuser or user.is_staff or any(g.name == 'ServiceDesk' for g in user.groups.all()):
        return 'service_desk'
    if any(g.name == 'Resolver' for g in user.groups.all()):
        return 'resolver'
    return 'employee'


def get_role_dashboard_url(user):
    if is_service_desk(user):
        return 'service_portal_dashboard'
    if is_resolver(user):
        return 'resolver_dashboard'
    return 'employee_dashboard'


def build_ticket_counts(tickets):
    total = tickets.count()
    resolved = tickets.filter(status='Resolved').count()
    return {
        'total': total,
        'open': tickets.filter(status='Open').count(),
        'in_progress': tickets.filter(status='In Progress').count(),
        'resolved': resolved,
        'unassigned': tickets.filter(assigned_to__isnull=True).count(),
        'resolution_rate': round((resolved / total) * 100) if total else 0,
    }


def authenticate_by_username_or_email(request, identifier, password):
    """Allow users to sign in with either their username or email address."""
    user = authenticate(request, username=identifier, password=password)
    if user is not None:
        return user

    matched = User.objects.filter(email__iexact=identifier).first()
    if matched is not None:
        return authenticate(request, username=matched.username, password=password)
    return None


def handle_portal_auth(request, portal_key, portal_name, portal_subtitle, form_action, dashboard_url):
    """Shared Login & Signup handler for all 3 portals."""
    if request.user.is_authenticated:
        return redirect(get_role_dashboard_url(request.user))

    active_tab = 'login'

    if request.method == 'POST':
        action = request.POST.get('action', 'login')

        if action == 'signup':
            active_tab = 'signup'
            username = request.POST.get('username', '').strip()
            email = request.POST.get('email', '').strip()
            password = request.POST.get('password', '')
            confirm_password = request.POST.get('confirm_password', '')

            if not username or not password:
                messages.error(request, 'Username and password are required.')
            elif password != confirm_password:
                messages.error(request, 'Passwords do not match.')
            elif len(password) < 6:
                messages.error(request, 'Password must be at least 6 characters long.')
            elif User.objects.filter(username__iexact=username).exists():
                messages.error(request, 'That username is already taken. Please choose another.')
            elif email and User.objects.filter(email__iexact=email).exists():
                messages.error(request, 'An account with that email already exists.')
            else:
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                )

                if portal_key == 'service_desk':
                    user.is_staff = True
                    user.save()
                    service_group, _ = Group.objects.get_or_create(name='ServiceDesk')
                    user.groups.add(service_group)
                elif portal_key == 'resolver':
                    resolver_group, _ = Group.objects.get_or_create(name='Resolver')
                    user.groups.add(resolver_group)

                login(request, user)
                request.session.set_expiry(REMEMBER_ME_SECONDS)
                messages.success(request, f'Welcome, {user.username}! Your {portal_name} account is ready.')
                return redirect(dashboard_url)

        else:
            active_tab = 'login'
            identifier = request.POST.get('username', '').strip()
            password = request.POST.get('password', '')
            remember_me = request.POST.get('remember_me') == 'on'

            user = authenticate_by_username_or_email(request, identifier, password)

            if user is None:
                messages.error(request, 'Invalid username/email or password.')
            elif portal_key == 'employee' and is_service_desk(user):
                messages.error(request, 'Please sign in through the IT Admin Portal login.')
                return redirect('service_portal_login')
            elif portal_key == 'employee' and is_resolver(user):
                messages.error(request, 'Please sign in through the IT Support Technician Portal login.')
                return redirect('resolver_login')
            elif portal_key == 'service_desk' and not is_service_desk(user):
                messages.error(request, 'Access denied. This login is for IT Admin Portal staff only.')
            elif portal_key == 'resolver' and not (is_resolver(user) or user.is_superuser):
                messages.error(request, 'Access denied. This login is for IT Support Technicians only.')
            else:
                login(request, user)
                # Remember Me keeps session for 14 days; unchecked expires on browser close
                request.session.set_expiry(REMEMBER_ME_SECONDS if remember_me else 0)
                return redirect(dashboard_url)

    return render(request, 'tickets/auth.html', {
        'active_tab': active_tab,
        'portal_name': portal_name,
        'portal_subtitle': portal_subtitle,
        'portal_key': portal_key,
        'allow_signup': True,
        'form_action': form_action,
    })


# ---------- Portal Hub & Shared Auth Routing ----------

def portal_hub(request):
    """Landing page showing the 3 separate portal logins."""
    if request.user.is_authenticated:
        return redirect(get_role_dashboard_url(request.user))
    return render(request, 'tickets/portal_hub.html')


def dashboard(request):
    """Smart redirect to the appropriate portal dashboard for the user's role."""
    if not request.user.is_authenticated:
        return redirect('portal_hub')
    return redirect(get_role_dashboard_url(request.user))


def auth_view(request):
    """Backward-compatible alias that opens the Portal Hub or redirects logged-in users."""
    return portal_hub(request)


def logout_view(request):
    """Log out the current user and return to the Portal Hub."""
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'You have been logged out.')
    return redirect('portal_hub')


# ---------- 1. Employee Portal ----------

def employee_login(request):
    """Dedicated Login & Signup page for Employees."""
    return handle_portal_auth(
        request,
        portal_key='employee',
        portal_name='Employee Portal',
        portal_subtitle='Submit IT support requests and track your own tickets.',
        form_action='employee_login',
        dashboard_url='employee_dashboard',
    )


@login_required
def employee_dashboard(request):
    """Employee Dashboard: shows only the logged-in employee's tickets."""
    if is_service_desk(request.user):
        return redirect('service_portal_dashboard')
    if is_resolver(request.user):
        return redirect('resolver_dashboard')

    tickets = Ticket.objects.select_related('created_by', 'assigned_to').filter(
        created_by=request.user
    )

    return render(request, 'tickets/dashboard.html', {
        'tickets': tickets,
        'counts': build_ticket_counts(tickets),
        'priorities': [choice[0] for choice in Ticket.PRIORITY_CHOICES],
        'statuses': [choice[0] for choice in Ticket.STATUS_CHOICES],
        'page_heading': 'IT Support Dashboard',
        'page_subtitle': 'Track your submitted IT support requests and updates.',
        'portal_mode': 'employee',
    })


# ---------- 2. IT Admin Portal ----------

def service_portal_login(request):
    """Dedicated Login & Signup page for the IT Admin Portal."""
    return handle_portal_auth(
        request,
        portal_key='service_desk',
        portal_name='IT Admin Portal',
        portal_subtitle='IT Admin login to triage tickets, set priority, and assign support technicians.',
        form_action='service_portal_login',
        dashboard_url='service_portal_dashboard',
    )


@login_required
def service_portal_dashboard(request):
    """IT Admin Portal Dashboard: view all tickets and manage assignments."""
    if not is_service_desk(request.user):
        messages.error(request, 'You do not have access to the IT Admin Portal.')
        return redirect(get_role_dashboard_url(request.user))

    tickets = Ticket.objects.select_related('created_by', 'assigned_to').all()

    return render(request, 'tickets/dashboard.html', {
        'tickets': tickets,
        'counts': build_ticket_counts(tickets),
        'priorities': [choice[0] for choice in Ticket.PRIORITY_CHOICES],
        'statuses': [choice[0] for choice in Ticket.STATUS_CHOICES],
        'page_heading': 'IT Admin Portal Dashboard',
        'page_subtitle': 'Manage all organization tickets, set priority, and assign support technicians.',
        'portal_mode': 'service_desk',
    })


# ---------- 3. IT Support Technician Portal ----------

def resolver_login(request):
    """Dedicated Login & Signup page for the IT Support Technician Portal."""
    return handle_portal_auth(
        request,
        portal_key='resolver',
        portal_name='IT Support Technician Portal',
        portal_subtitle='Support technician portal to pick up, work on, and resolve tickets.',
        form_action='resolver_login',
        dashboard_url='resolver_dashboard',
    )


@login_required
def resolver_dashboard(request):
    """IT Support Technician Dashboard: shows assigned tickets and unassigned queue."""
    if not (is_resolver(request.user) or is_service_desk(request.user)):
        messages.error(request, 'You do not have access to the IT Support Technician Portal.')
        return redirect(get_role_dashboard_url(request.user))

    tickets = Ticket.objects.select_related('created_by', 'assigned_to').filter(
        assigned_to=request.user
    )

    return render(request, 'tickets/dashboard.html', {
        'tickets': tickets,
        'counts': build_ticket_counts(tickets),
        'priorities': [choice[0] for choice in Ticket.PRIORITY_CHOICES],
        'statuses': [choice[0] for choice in Ticket.STATUS_CHOICES],
        'page_heading': 'IT Support Technician Queue',
        'page_subtitle': 'View and resolve tickets assigned to you.',
        'portal_mode': 'resolver',
    })


@login_required
def export_tickets_csv(request):
    """Download all support tickets as a CSV report (IT Admin Portal only)."""
    if not is_service_desk(request.user):
        messages.error(request, 'Only IT Admin Portal staff can export CSV reports.')
        return redirect(get_role_dashboard_url(request.user))

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="it_helpdesk_tickets.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Ticket ID', 'Title', 'Priority', 'Status',
        'Created By', 'Assigned To', 'Created At',
        'Assigned At', 'Resolved At', 'Resolution Time',
    ])

    tickets = Ticket.objects.select_related('created_by', 'assigned_to').all()
    for ticket in tickets:
        writer.writerow([
            ticket.id,
            ticket.title,
            ticket.priority,
            ticket.status,
            ticket.created_by.username,
            ticket.assigned_to.username if ticket.assigned_to else 'Unassigned',
            ticket.created_at.strftime('%Y-%m-%d %H:%M'),
            ticket.assigned_at.strftime('%Y-%m-%d %H:%M') if ticket.assigned_at else '',
            ticket.resolved_at.strftime('%Y-%m-%d %H:%M') if ticket.resolved_at else '',
            ticket.resolution_time_display or '',
        ])

    return response


# ---------- Shared Ticket Views ----------

@login_required
def create_ticket(request):
    """Create a new support ticket. Only Employees can create tickets."""
    if is_service_desk(request.user) or is_resolver(request.user):
        messages.error(request, 'Only employees can create support tickets.')
        return redirect(get_role_dashboard_url(request.user))

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        attachment = request.FILES.get('attachment')

        # Priority is always set to Medium for new employee tickets; Service Portal can update it later.
        priority = 'Medium'

        if not title or not description:
            messages.error(request, 'Please fill in both the title and description.')
        elif len(description) > MAX_DESCRIPTION_LENGTH:
            messages.error(
                request,
                f'Description must be {MAX_DESCRIPTION_LENGTH} characters or fewer.',
            )
        elif attachment and os.path.splitext(attachment.name)[1].lower() not in ALLOWED_ATTACHMENT_EXTS:
            messages.error(
                request,
                'Only PNG, JPG, JPEG, WEBP, GIF images or PDF files are allowed.',
            )
        elif attachment and attachment.size > MAX_ATTACHMENT_BYTES:
            messages.error(request, 'Attachment must be 5 MB or smaller.')
        else:
            ticket = Ticket.objects.create(
                title=title,
                description=description,
                priority=priority,
                created_by=request.user,
                attachment=attachment,
            )
            messages.success(request, f'Ticket #{ticket.id} has been created.')
            return redirect('ticket_detail', ticket_id=ticket.id)

    return render(request, 'tickets/create_ticket.html', {
        'priorities': [choice[0] for choice in Ticket.PRIORITY_CHOICES],
        'max_description_length': MAX_DESCRIPTION_LENGTH,
        'can_set_priority': False,
    })


@login_required
def ticket_detail(request, ticket_id):
    """View a ticket's details, post comments, and apply role-based actions."""
    ticket = get_object_or_404(
        Ticket.objects.select_related('created_by', 'assigned_to'),
        id=ticket_id,
    )

    staff_user = is_service_desk(request.user)
    resolver_user = is_resolver(request.user)

    # Check access permission based on role
    if staff_user:
        has_access = True
    elif resolver_user:
        has_access = ticket.assigned_to == request.user
    else:
        has_access = ticket.created_by == request.user

    if not has_access:
        messages.error(request, 'You do not have permission to view that ticket.')
        return redirect(get_role_dashboard_url(request.user))

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add_comment':
            message = request.POST.get('message', '').strip()
            if not message:
                messages.error(request, 'Comment message cannot be empty.')
            else:
                Comment.objects.create(
                    ticket=ticket,
                    author=request.user,
                    message=message,
                )
                messages.success(request, 'Comment posted.')
            return redirect('ticket_detail', ticket_id=ticket.id)

        elif action == 'update_ticket' and staff_user:
            # Service Portal controls ONLY Priority and Assign To (Status is updated by Resolvers)
            new_priority = request.POST.get('priority', ticket.priority)
            assigned_to_id = request.POST.get('assigned_to', '')

            if new_priority in VALID_PRIORITIES:
                ticket.priority = new_priority

            if assigned_to_id == 'unassigned':
                ticket.assigned_to = None
                ticket.assigned_at = None
            elif assigned_to_id.isdigit():
                assignee = User.objects.filter(id=int(assigned_to_id)).first()
                if assignee is not None:
                    if ticket.assigned_to_id != assignee.id or ticket.assigned_at is None:
                        ticket.assigned_at = timezone.now()
                    ticket.assigned_to = assignee

            ticket.save()
            messages.success(request, 'Ticket updated successfully.')
            return redirect('ticket_detail', ticket_id=ticket.id)

        elif action == 'update_ticket' and resolver_user:
            new_status = request.POST.get('status', ticket.status)
            if new_status in VALID_STATUSES:
                if new_status == 'Resolved' and (ticket.status != 'Resolved' or ticket.resolved_at is None):
                    ticket.resolved_at = timezone.now()
                elif new_status != 'Resolved':
                    ticket.resolved_at = None
                ticket.status = new_status
            if request.POST.get('assign_to_me') == 'on':
                if ticket.assigned_to_id != request.user.id or ticket.assigned_at is None:
                    ticket.assigned_at = timezone.now()
                ticket.assigned_to = request.user
            ticket.save()
            messages.success(request, 'Ticket status updated.')
            return redirect('ticket_detail', ticket_id=ticket.id)

        elif action == 'assign_self' and (staff_user or resolver_user):
            if ticket.assigned_to_id != request.user.id or ticket.assigned_at is None:
                ticket.assigned_at = timezone.now()
            ticket.assigned_to = request.user
            ticket.save()
            messages.success(request, f'Ticket #{ticket.id} assigned to you.')
            return redirect('ticket_detail', ticket_id=ticket.id)

    # List of assignable users for Service Portal staff
    assignable_users = User.objects.filter(
        Q(is_staff=True) | Q(groups__name__in=['Resolver', 'ServiceDesk'])
    ).distinct().order_by('username')

    comments = list(ticket.comments.select_related('author').prefetch_related('author__groups').all())
    for comment in comments:
        comment.author_role = get_user_role(comment.author)

    return render(request, 'tickets/ticket_detail.html', {
        'ticket': ticket,
        'comments': comments,
        'priorities': [choice[0] for choice in Ticket.PRIORITY_CHOICES],
        'statuses': [choice[0] for choice in Ticket.STATUS_CHOICES],
        'assignable_users': assignable_users,
        'is_service_desk': staff_user,
        'is_resolver': resolver_user,
    })
