"""SonarQube real y efímero en CI. Sus resultados se guardan como evidencias."""
import base64
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'http://127.0.0.1:9000'
ROOT = Path(__file__).resolve().parent.parent


def call(path, *, data=None, user='admin', password='admin', token=None):
    credentials = f'{token}:' if token else f'{user}:{password}'
    headers = {'Authorization': 'Basic ' + base64.b64encode(credentials.encode()).decode()}
    request = urllib.request.Request(BASE + path, headers=headers,
                                    data=urllib.parse.urlencode(data).encode() if data is not None else None)
    with urllib.request.urlopen(request, timeout=20) as response:
        body = response.read()
        return json.loads(body) if body else {}


def main():
    for _ in range(150):
        try:
            if call('/api/system/status').get('status') == 'UP':
                break
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(2)
    else:
        raise RuntimeError('SonarQube no inició dentro del plazo.')
    password = secrets.token_urlsafe(32)
    print('::add-mask::' + password, flush=True)
    call('/api/users/change_password', data={'login': 'admin', 'previousPassword': 'admin', 'password': password})
    token = call('/api/user_tokens/generate', password=password, data={'name': 'ephemeral-ci'})['token']
    print('::add-mask::' + token, flush=True)
    call('/api/projects/create', token=token, data={'project': 'dulce-arte-eva4', 'name': 'Dulce Arte EVA 4', 'visibility': 'private'})
    environment = dict(os.environ, SONAR_TOKEN=token, SONAR_HOST_URL=BASE)
    subprocess.run(['docker', 'run', '--rm', '--network', 'host', '--user', f'{os.getuid()}:{os.getgid()}',
                    '-e', 'SONAR_USER_HOME=/tmp/.sonar', '-e', 'SONAR_TOKEN', '-e', 'SONAR_HOST_URL',
                    '-v', f'{ROOT}:/usr/src', 'sonarsource/sonar-scanner-cli:latest',
                    '-Dsonar.working.directory=/usr/src/.scannerwork'],
                   cwd=ROOT, env=environment, check=True)
    info = dict(line.split('=', 1) for line in (ROOT / '.scannerwork/report-task.txt').read_text().splitlines() if '=' in line)
    for _ in range(90):
        task = call('/api/ce/task?' + urllib.parse.urlencode({'id': info['ceTaskId']}), token=token)['task']
        if task['status'] == 'SUCCESS':
            break
        if task['status'] in ['FAILED', 'CANCELED']:
            raise RuntimeError('SonarQube no completó el análisis: ' + task['status'])
        time.sleep(2)
    else:
        raise RuntimeError('SonarQube no entregó resultados a tiempo.')
    try:
        hotspots = call('/api/hotspots/search?projectKey=dulce-arte-eva4&ps=100', token=token)
    except urllib.error.HTTPError as exc:
        hotspots = {'status': 'unavailable', 'http_status': exc.code,
                    'error': exc.read().decode('utf-8', errors='replace')}
    results = {
        'issues': call('/api/issues/search?componentKeys=dulce-arte-eva4&ps=500', token=token),
        'hotspots': hotspots,
        'quality_gate': call('/api/qualitygates/project_status?projectKey=dulce-arte-eva4', token=token),
        'source_commit': os.getenv('GITHUB_SHA'),
    }
    folder = ROOT / 'evidencias/raw/sonarqube'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'resultados.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    findings = [{key: issue.get(key) for key in ['key', 'rule', 'severity', 'component', 'line', 'message', 'type']}
                for issue in results['issues'].get('issues', [])]
    print('SAST_FINDINGS=' + json.dumps(findings[:25], ensure_ascii=True))
    print('SAST_TOTAL=' + str(results['issues'].get('total', len(findings))))
    print('SAST_HOTSPOTS=' + str(len(hotspots['hotspots']) if 'hotspots' in hotspots else hotspots))
    print('SAST_QUALITY_GATE=' + results['quality_gate']['projectStatus']['status'])


if __name__ == '__main__':
    main()
