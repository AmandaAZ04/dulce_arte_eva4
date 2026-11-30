import json
import secrets
from django.contrib.auth.hashers import make_password, check_password, identify_hasher
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Comprueba hashing con una contraseña efímera sin divulgar credenciales de usuarios.'

    def handle(self, *args, **options):
        password = secrets.token_urlsafe(32)
        first, second = make_password(password), make_password(password)
        result = {'algorithm': identify_hasher(first).algorithm,
                  'plaintext_stored': first == password,
                  'different_salts': first.split('$')[2] != second.split('$')[2],
                  'password_check': check_password(password, first),
                  'format': 'algorithm$iterations$salt$hash'}
        self.stdout.write(json.dumps(result, indent=2))
