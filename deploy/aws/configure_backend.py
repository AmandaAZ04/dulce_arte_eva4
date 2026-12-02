"""Finaliza backend en EC2 después de conocer la URL HTTPS del frontend."""
import argparse
import os
from pathlib import Path
import subprocess
from urllib.parse import urlparse
from dotenv import dotenv_values

ROOT = Path('/srv/dulce_arte')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('frontend_url')
    args = parser.parse_args()
    url = urlparse(args.frontend_url)
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.cloudfront.net') or url.path not in ['', '/'] or url.query or url.fragment:
        parser.error('Se requiere la URL HTTPS CloudFront devuelta por esta pila.')
    frontend = f'https://{url.hostname}'
    env_file = Path('/etc/dulce_arte/runtime.env')
    values = dict(dotenv_values(env_file))
    values.update(PUBLIC_BASE_URL=frontend, CSRF_TRUSTED_ORIGINS=frontend)
    values.setdefault('BACKUP_DIRECTORY', '/var/lib/dulce_arte/backups')
    values.setdefault('BACKUP_PG_BIN', '/usr/lib/postgresql/18/bin')
    values.setdefault('BACKUP_RDS_RETENTION_DAYS', '7')
    backup_dir = Path(values['BACKUP_DIRECTORY'])
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
    import grp
    os.chown(backup_dir, 0, grp.getgrnam('www-data').gr_gid)
    os.chmod(backup_dir, 0o770)
    env_file.write_text(''.join(f'{key}={value}\n' for key, value in values.items()))
    os.environ.update(values)
    python = str(ROOT / '.venv/bin/python')
    for arguments in [['manage.py', 'migrate', '--noinput'], ['manage.py', 'cargar_demo']]:
        subprocess.run([python, *arguments], cwd=ROOT, check=True)
    if values.get('AWS_STORAGE_BUCKET_NAME'):
        subprocess.run([python, str(ROOT / 'scripts/publish_static.py')], cwd=ROOT, check=True)
    else:
        subprocess.run([python, 'manage.py', 'collectstatic', '--noinput'], cwd=ROOT, check=True)
    subprocess.run([python, 'manage.py', 'check', '--deploy'], cwd=ROOT, check=True)
    # El servicio no necesita escribir en el código ni en sus secretos.
    Path('/etc/systemd/system/dulce-arte.service').write_text('''[Unit]
Description=Dulce Arte API EVA4
After=network-online.target
Wants=network-online.target
[Service]
User=www-data
Group=www-data
WorkingDirectory=/srv/dulce_arte
EnvironmentFile=/etc/dulce_arte/runtime.env
ExecStart=/srv/dulce_arte/.venv/bin/gunicorn dulce_arte.wsgi:application --bind 127.0.0.1:8000 --workers 2 --timeout 30 --error-logfile -
Restart=on-failure
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/dulce_arte/backups
ReadOnlyPaths=/srv/dulce_arte /etc/dulce_arte
[Install]
WantedBy=multi-user.target
''')
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', 'dulce-arte'], check=True)
    subprocess.run(['systemctl', 'restart', 'dulce-arte'], check=True)
    print('Backend configurado. Crear cuenta del equipo por un canal administrativo autorizado.')


if __name__ == '__main__':
    main()
