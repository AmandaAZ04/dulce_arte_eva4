"""Completa la pila propia mediante SSM sin exportar credenciales.

Ejecutar desde AWS CloudShell: python3 scripts/finalizar_aws.py
"""
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import boto3
from botocore.exceptions import ClientError

STACK = os.environ.get('DULCE_STACK', 'dulce-arte-eva4')
SESSION = boto3.Session(region_name='us-east-2')
CF = SESSION.client('cloudformation')
SSM = SESSION.client('ssm')
ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / 'evidencias' / 'raw' / 'aws'


def log(message):
    print(time.strftime('%H:%M:%S UTC', time.gmtime()), message, flush=True)


def remote(instance, commands, label):
    command = SSM.send_command(
        InstanceIds=[instance], DocumentName='AWS-RunShellScript',
        Comment='EVA4: ' + label,
        Parameters={'commands': ['set -eu\n' + commands], 'executionTimeout': ['1800']},
        TimeoutSeconds=1800,
    )['Command']['CommandId']
    log(label + ': comando ' + command)
    for _ in range(180):
        time.sleep(10)
        try:
            result = SSM.get_command_invocation(CommandId=command, InstanceId=instance)
        except SSM.exceptions.InvocationDoesNotExist:
            continue
        if result['Status'] in ['Pending', 'InProgress', 'Delayed']:
            continue
        # Los comandos utilizados aqu� nunca imprimen secretos.
        log(label + ': ' + result['Status'])
        output = result.get('StandardOutputContent', '')
        error = result.get('StandardErrorContent', '')
        (EVIDENCE / (label + '.txt')).write_text(output + '\n' + error)
        if result['Status'] != 'Success':
            log(output[-2500:] + error[-2500:])
            raise RuntimeError(label + ' fall�; consultar evidencia y SSM')
        log(output[-1200:])
        return
    raise TimeoutError(label)


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    for _ in range(90):
        stack = CF.describe_stacks(StackName=STACK)['Stacks'][0]
        status = stack['StackStatus']
        log('CloudFormation: ' + status)
        if status == 'CREATE_COMPLETE':
            break
        if status != 'CREATE_IN_PROGRESS':
            raise RuntimeError('Revisar eventos de CloudFormation: ' + status)
        time.sleep(30)
    else:
        raise TimeoutError('CloudFormation')
    outputs = {item['OutputKey']: item['OutputValue'] for item in stack['Outputs']}
    (EVIDENCE / 'outputs.json').write_text(json.dumps(outputs, indent=2))
    log('URL: ' + outputs['FrontendUrl'])
    for key in ['FrontendInstance', 'BackendInstance']:
        for _ in range(60):
            found = SSM.describe_instance_information(
                Filters=[{'Key': 'InstanceIds', 'Values': [outputs[key]]}]
            )['InstanceInformationList']
            if found and found[0]['PingStatus'] == 'Online':
                break
            time.sleep(15)
        else:
            raise TimeoutError('SSM: ' + key)
        # Cloud-init puede devolver error recuperable; se verifican sus archivos
        # y se repite bootstrap despu�s de que IAM y RDS hayan terminado.
        remote(outputs[key], 'cloud-init status --wait || true\ntest -x /srv/dulce_arte/.venv/bin/python\ntest -d /srv/dulce_arte/.git\ngit -C /srv/dulce_arte rev-parse HEAD', key + '-init')
    remote(outputs['BackendInstance'],
           'cd /srv/dulce_arte\n.venv/bin/python deploy/aws/bootstrap_backend.py\n'
           '.venv/bin/python deploy/aws/configure_backend.py ' + outputs['FrontendUrl'] + '\n'
           'nginx -t\nsystemctl is-active dulce-arte nginx', 'backend-configuracion')
    for _ in range(40):
        try:
            with urlopen(outputs['FrontendUrl'] + '/api/health/', timeout=20) as response:
                if response.status == 200:
                    log('HTTPS y API: ' + response.read().decode())
                    break
        except (HTTPError, URLError, TimeoutError) as exc:
            log('Esperando HTTPS/API: ' + str(exc))
        time.sleep(15)
    else:
        raise RuntimeError('La API p�blica no responde 200')
    rds = SESSION.client('rds')
    snapshot = 'dulce-arte-eva4-manual-' + time.strftime('%Y%m%d%H%M%S', time.gmtime())
    rds.create_db_snapshot(DBInstanceIdentifier=outputs['DatabaseId'], DBSnapshotIdentifier=snapshot)
    log('Snapshot manual solicitado: ' + snapshot)
    subprocess.run(['python3', str(ROOT / 'scripts' / 'collect_aws_evidence.py'), STACK,
                    '--output', str(EVIDENCE / 'configuracion.json')], check=True, cwd=ROOT)
    log('INICIALIZACION_COMPLETA; faltan CRUD, DAST y retirar permiso bootstrap.')


if __name__ == '__main__':
    main()

