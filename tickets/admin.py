from django.contrib import admin
from .models import Ticket, Comment


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'priority', 'status', 'created_by', 'assigned_to', 'assigned_at', 'resolved_at', 'created_at')
    list_filter = ('priority', 'status')
    search_fields = ('title', 'description', 'created_by__username')


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'ticket', 'author', 'created_at')
    search_fields = ('message', 'author__username', 'ticket__title')
