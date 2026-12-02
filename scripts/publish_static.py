"""Publica estáticos privados con PutObject y conserva versiones anteriores en S3."""
import mimetypes
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dulce_arte.settings')

import django
django.setup()

from django.conf import settings
from django.contrib.staticfiles.finders import get_finders
import boto3


def main():
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    if not bucket:
        raise RuntimeError('Se requiere un bucket de estáticos configurado.')
    client = boto3.client('s3', region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-2'))
    seen = set()
    for finder in get_finders():
        for path, storage in finder.list(['CVS', '.*', '*~']):
            prefix = getattr(storage, 'prefix', None)
            destination = ((prefix + '/') if prefix else '') + path.replace(os.sep, '/')
            if destination in seen:
                continue
            seen.add(destination)
            mime = mimetypes.guess_type(destination)[0] or 'application/octet-stream'
            with storage.open(path, 'rb') as source:
                client.put_object(Bucket=bucket, Key='static/' + destination, Body=source,
                                  ContentType=mime, ServerSideEncryption='AES256')
    print(str(len(seen)) + ' archivos estáticos publicados sin eliminar versiones anteriores.')


if __name__ == '__main__':
    main()
