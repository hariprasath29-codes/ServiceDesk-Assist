from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse
from .models import Ticket, Comment


class HelpdeskPortalTests(TestCase):
    def setUp(self):
        self.resolver_group, _ = Group.objects.get_or_create(name='Resolver')

        self.employee = User.objects.create_user(username='alice', password='password123')
        self.other_employee = User.objects.create_user(username='bob', password='password123')
        self.staff = User.objects.create_user(
            username='service_admin', password='password123', is_staff=True
        )
        self.resolver = User.objects.create_user(
            username='resolver_eng', password='password123', is_staff=False
        )
        self.resolver.groups.add(self.resolver_group)

        self.ticket_alice = Ticket.objects.create(
            title='Laptop Wi-Fi issue',
            description='Cannot connect to corporate Wi-Fi.',
            priority='Medium',
            status='Open',
            created_by=self.employee,
        )
        self.ticket_bob = Ticket.objects.create(
            title='Printer jam',
            description='Floor 3 printer is jammed.',
            priority='High',
            status='Open',
            created_by=self.other_employee,
            assigned_to=self.resolver,
        )

    def test_portal_hub_renders_all_three_logins(self):
        response = self.client.get(reverse('portal_hub'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('employee_login'))
        self.assertContains(response, reverse('service_portal_login'))
        self.assertContains(response, reverse('resolver_login'))

    def test_employee_signup_and_login_flow(self):
        response = self.client.post(reverse('employee_login'), {
            'action': 'signup',
            'username': 'charlie',
            'email': 'charlie@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
        })
        self.assertRedirects(response, reverse('employee_dashboard'))
        self.assertTrue(User.objects.filter(username='charlie', is_staff=False).exists())

    def test_employee_restricted_from_other_portals(self):
        self.client.login(username='alice', password='password123')
        self.assertRedirects(
            self.client.get(reverse('service_portal_dashboard')),
            reverse('employee_dashboard'),
        )
        self.assertRedirects(
            self.client.get(reverse('resolver_dashboard')),
            reverse('employee_dashboard'),
        )
        # Employee only sees own ticket
        dash = self.client.get(reverse('employee_dashboard'))
        self.assertContains(dash, 'Laptop Wi-Fi issue')
        self.assertNotContains(dash, 'Printer jam')

    def test_service_portal_can_view_all_and_assign_resolver(self):
        self.client.login(username='service_admin', password='password123')
        dash = self.client.get(reverse('service_portal_dashboard'))
        self.assertContains(dash, 'Laptop Wi-Fi issue')
        self.assertContains(dash, 'Printer jam')

        self.client.post(reverse('ticket_detail', args=[self.ticket_alice.id]), {
            'action': 'update_ticket',
            'priority': 'High',
            'status': 'Resolved',
            'assigned_to': str(self.resolver.id),
        })
        self.ticket_alice.refresh_from_db()
        self.assertEqual(self.ticket_alice.priority, 'High')
        # Service Portal cannot change status — stays Open for the Resolver to update
        self.assertEqual(self.ticket_alice.status, 'Open')
        self.assertEqual(self.ticket_alice.assigned_to, self.resolver)

    def test_resolver_login_queue_and_resolve_ticket(self):
        response = self.client.post(reverse('resolver_login'), {
            'username': 'resolver_eng',
            'password': 'password123',
        })
        self.assertRedirects(response, reverse('resolver_dashboard'))

        dash = self.client.get(reverse('resolver_dashboard'))
        # Sees ONLY tickets assigned to them (bob); unassigned tickets (alice) are Admin-only
        self.assertContains(dash, 'Printer jam')
        self.assertNotContains(dash, 'Laptop Wi-Fi issue')
        self.assertRedirects(
            self.client.get(reverse('ticket_detail', args=[self.ticket_alice.id])),
            reverse('resolver_dashboard'),
        )

        self.client.post(reverse('ticket_detail', args=[self.ticket_bob.id]), {
            'action': 'update_ticket',
            'status': 'Resolved',
            'assign_to_me': 'on',
        })
        self.ticket_bob.refresh_from_db()
        self.assertEqual(self.ticket_bob.status, 'Resolved')
        self.assertEqual(self.ticket_bob.assigned_to, self.resolver)

        # Resolver cannot change ticket priority
        self.client.post(reverse('ticket_detail', args=[self.ticket_bob.id]), {
            'action': 'update_ticket',
            'priority': 'Low',
            'status': 'Resolved',
        })
        self.ticket_bob.refresh_from_db()
        self.assertEqual(self.ticket_bob.priority, 'High')

        self.client.post(reverse('ticket_detail', args=[self.ticket_bob.id]), {
            'action': 'add_comment',
            'message': 'Cleared paper jam and tested.',
        })
        self.assertEqual(Comment.objects.filter(ticket=self.ticket_bob).count(), 1)

    def test_login_with_email_and_remember_me(self):
        self.employee.email = 'alice@company.com'
        self.employee.save()

        response = self.client.post(reverse('employee_login'), {
            'action': 'login',
            'username': 'alice@company.com',
            'password': 'password123',
            'remember_me': 'on',
        })
        self.assertRedirects(response, reverse('employee_dashboard'))
        self.assertGreater(self.client.session.get_expiry_age(), 0)

    def test_service_portal_and_resolver_signup(self):
        sp_response = self.client.post(reverse('service_portal_login'), {
            'action': 'signup',
            'username': 'sp_new',
            'email': 'sp_new@company.com',
            'password': 'password123',
            'confirm_password': 'password123',
        })
        self.assertRedirects(sp_response, reverse('service_portal_dashboard'))
        sp_user = User.objects.get(username='sp_new')
        self.assertTrue(sp_user.is_staff)
        self.assertTrue(sp_user.groups.filter(name='ServiceDesk').exists())
        self.client.logout()

        res_response = self.client.post(reverse('resolver_login'), {
            'action': 'signup',
            'username': 'res_new',
            'email': 'res_new@company.com',
            'password': 'password123',
            'confirm_password': 'password123',
        })
        self.assertRedirects(res_response, reverse('resolver_dashboard'))
        res_user = User.objects.get(username='res_new')
        self.assertFalse(res_user.is_staff)
        self.assertTrue(res_user.groups.filter(name='Resolver').exists())

    def test_password_reset_page_loads(self):
        response = self.client.get(reverse('password_reset'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Forgot Password')

    def test_only_employees_can_create_tickets(self):
        # Service Portal cannot see button or access create_ticket
        self.client.login(username='service_admin', password='password123')
        sp_dash = self.client.get(reverse('service_portal_dashboard'))
        self.assertNotContains(sp_dash, '+ New Ticket')
        self.assertNotContains(sp_dash, '+ Create Ticket')
        self.assertRedirects(
            self.client.get(reverse('create_ticket')),
            reverse('service_portal_dashboard'),
        )
        self.client.logout()

        # Resolver cannot see button or access create_ticket
        self.client.login(username='resolver_eng', password='password123')
        res_dash = self.client.get(reverse('resolver_dashboard'))
        self.assertNotContains(res_dash, '+ New Ticket')
        self.assertNotContains(res_dash, '+ Create Ticket')
        self.assertRedirects(
            self.client.get(reverse('create_ticket')),
            reverse('resolver_dashboard'),
        )

    def test_service_portal_csv_export(self):
        # Employee blocked from CSV export
        self.client.login(username='alice', password='password123')
        self.assertRedirects(
            self.client.get(reverse('export_tickets_csv')),
            reverse('employee_dashboard'),
        )
        self.client.logout()

        # Service Portal downloads CSV
        self.client.login(username='service_admin', password='password123')
        res = self.client.get(reverse('export_tickets_csv'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Type'], 'text/csv')
        self.assertContains(res, 'Laptop Wi-Fi issue')
        self.assertContains(res, 'Printer jam')

    def test_ticket_detail_renders_status_timeline(self):
        self.client.login(username='alice', password='password123')
        res = self.client.get(reverse('ticket_detail', args=[self.ticket_alice.id]))
        self.assertContains(res, 'timeline-steps')
        self.assertContains(res, 'IT Quick-Fix Bot')
