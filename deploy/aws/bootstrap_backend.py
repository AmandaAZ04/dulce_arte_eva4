"""Inicialización en EC2: rol DB dedicado y secretos obtenidos con IAM."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import boto3
import psycopg
from psycopg import sql


def main():
    config = json.loads(Path('/etc/dulce_arte/bootstrap.json').read_text())
    sm = boto3.client('secretsmanager', region_name=config['region'])

    def secret(arn):
        return json.loads(sm.get_secret_value(SecretId=arn)['SecretString'])

    app = secret(config['app_secret'])['key']
    origin = secret(config['origin_secret'])['key']
    owner = secret(config['db_secret'])
    db_password = hmac.new(app.encode(), b'dulce-runtime-database-v1', hashlib.sha256).hexdigest()
    with psycopg.connect(host=config['db_host'], dbname='dulce_arte', user=owner['username'],
                         password=owner['password'], sslmode='verify-full',
                         sslrootcert='/etc/dulce_arte/global-bundle.pem', connect_timeout=15,
                         autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', ['dulce_app'])
            if cursor.fetchone() is None:
                cursor.execute(sql.SQL('CREATE ROLE dulce_app LOGIN PASSWORD {}').format(sql.Literal(db_password)))
            else:
                cursor.execute(sql.SQL('ALTER ROLE dulce_app PASSWORD {}').format(sql.Literal(db_password)))
            # RDS's administrator is not a PostgreSQL superuser. PostgreSQL 16+
            # requires SET ROLE membership to transfer ownership to this role.
            cursor.execute(sql.SQL('GRANT dulce_app TO {} WITH SET TRUE').format(sql.Identifier(owner['username'])))
            try:
                cursor.execute('ALTER DATABASE dulce_arte OWNER TO dulce_app')
                cursor.execute('ALTER SCHEMA public OWNER TO dulce_app')
            finally:
                cursor.execute(sql.SQL('REVOKE dulce_app FROM {}').format(sql.Identifier(owner['username'])))
            cursor.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
    values = {
        'DJANGO_SECRET_KEY': app, 'GATEWAY_ORIGIN_SECRET': origin,
        'DJANGO_DEBUG': 'false', 'DJANGO_ALLOWED_HOSTS': 'localhost,127.0.0.1,dulce.internal',
        'HTTPS': 'true', 'AWS_DEPLOYMENT': 'true', 'DB_NAME': 'dulce_arte', 'DB_USER': 'dulce_app',
        'DB_PASSWORD': db_password, 'DB_HOST': config['db_host'], 'DB_PORT': '5432',
        'DB_SSLMODE': 'verify-full', 'DB_SSLROOTCERT': '/etc/dulce_arte/global-bundle.pem',
        'AWS_DEFAULT_REGION': config['region'], 'AWS_STORAGE_BUCKET_NAME': config['bucket'],
    }
    destination = Path('/etc/dulce_arte/runtime.env')
    destination.write_text(''.join(f'{key}={value}\n' for key, value in values.items()))
    os.chmod(destination, 0o640)
    import grp
    os.chown(destination.parent, 0, grp.getgrnam('www-data').gr_gid)
    os.chown(destination, 0, grp.getgrnam('www-data').gr_gid)
    print('Configuración escrita; no se han registrado secretos. Revocar permiso bootstrap tras verificar.')


if __name__ == '__main__':
    main()
