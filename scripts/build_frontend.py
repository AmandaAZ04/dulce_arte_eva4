"""Exporta las plantillas para servirlas en una EC2 independiente."""
import shutil
from pathlib import Path
from django.conf import settings
import django

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'frontend' / 'dist'


def main():
    if not settings.configured:
        settings.configure(
            SECRET_KEY='build-only-no-runtime-secret', STATIC_URL='/static/',
            INSTALLED_APPS=['django.contrib.staticfiles'],
            TEMPLATES=[{'BACKEND': 'django.template.backends.django.DjangoTemplates',
                        'DIRS': [ROOT / 'templates'], 'APP_DIRS': True}],
        )
    django.setup()
    from django.template.loader import render_to_string
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pages = {'index.html': 'inicio.html', 'cuenta/index.html': 'cuenta.html',
             'equipo/index.html': 'equipo.html', 'mis-pedidos/index.html': 'pedidos.html',
             'producto/index.html': 'producto.html', 'seguimiento/index.html': 'seguimiento.html'}
    for destination, template in pages.items():
        path = OUTPUT / destination
        path.parent.mkdir(parents=True, exist_ok=True)
        html = render_to_string(template, {'direccion': 'Retiro en el mesón de Dulce Arte',
                                          'producto_id': '', 'token': ''})
        path.write_text(html, encoding='utf-8')
    shutil.copytree(ROOT / 'static', OUTPUT / 'static', dirs_exist_ok=True)
    print(f'Frontend exportado: {len(pages)} páginas y recursos estáticos.')


if __name__ == '__main__':
    main()
