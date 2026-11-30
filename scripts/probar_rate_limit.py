"""Prueba acotada y verificable del endpoint propio de API Gateway."""
import argparse
import collections
import concurrent.futures
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('url', help='URL propia de API Gateway, terminada en /api/health/')
    parser.add_argument('--requests', type=int, default=40)
    parser.add_argument('--output', default='evidencias/rate-limit.json')
    args = parser.parse_args()
    target = urllib.parse.urlparse(args.url)
    if target.scheme != 'https' or not target.hostname or not target.hostname.endswith('.amazonaws.com'):
        parser.error('Usa la URL HTTPS de tu API Gateway execute-api.')
    if '.execute-api.' not in target.hostname or target.path != '/api/health/' or target.query:
        parser.error('Prueba exclusivamente /api/health/ mediante execute-api.')
    if not 10 <= args.requests <= 100:
        parser.error('La prueba admite de 10 a 100 solicitudes.')

    def request(_):
        start = time.monotonic()
        try:
            with urllib.request.urlopen(args.url, timeout=15) as response:
                status = response.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        except (urllib.error.URLError, TimeoutError):
            status = 'connection_error'
        return {'status': status, 'milliseconds': round((time.monotonic()-start)*1000)}

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(request, range(args.requests)))
    counts = dict(collections.Counter(str(item['status']) for item in responses))
    result = {'timestamp': datetime.now(timezone.utc).isoformat(), 'url': args.url,
              'requests': args.requests, 'counts': counts, 'responses': responses,
              'verified': '200' in counts and '429' in counts,
              'note': 'Throttling best-effort: no se exige un rechazo exacto por umbral.'}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'counts': counts, 'verified': result['verified']}))
    raise SystemExit(0 if result['verified'] else 1)


if __name__ == '__main__':
    main()
