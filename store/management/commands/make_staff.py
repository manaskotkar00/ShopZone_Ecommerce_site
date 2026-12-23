from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Give a user access to the store panel (/store/). Usage: python manage.py make_staff <username>"

    def add_arguments(self, parser):
        parser.add_argument('username')
        parser.add_argument('--remove', action='store_true', help='Remove store access instead')

    def handle(self, *args, **opts):
        User = get_user_model()
        user = User.objects.filter(username__iexact=opts['username']).first() \
            or User.objects.filter(email__iexact=opts['username']).first()
        if not user:
            names = ", ".join(User.objects.values_list('username', flat=True)[:10]) or "(no users yet, sign up first)"
            raise CommandError(f"No user '{opts['username']}'. Existing users: {names}")
        user.is_staff = not opts['remove']
        user.save(update_fields=['is_staff'])
        self.stdout.write(self.style.SUCCESS(
            f"{user.username} {'can now open' if user.is_staff else 'no longer has access to'} the store panel at /store/"))
