"""Lectura de configuraciones de la pila propia, sin valores secretos."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import boto3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stack')
    parser.add_argument('--region', default='us-east-2')
    parser.add_argument('--output', default='evidencias/raw/aws/configuracion.json')
    args = parser.parse_args()
    session = boto3.Session(region_name=args.region)
    stack = session.client('cloudformation').describe_stacks(StackName=args.stack)['Stacks'][0]
    outputs = {item['OutputKey']: item['OutputValue'] for item in stack['Outputs']}
    database = session.client('rds').describe_db_instances(DBInstanceIdentifier=outputs['DatabaseId'])['DBInstances'][0]
    api_id = outputs['ApiUrl'].split('//')[1].split('.')[0]
    gateway = session.client('apigatewayv2')
    s3 = session.client('s3')
    bucket = outputs['AssetsBucket']
    result = {
        'timestamp': datetime.now(timezone.utc).isoformat(), 'region': args.region,
        'stack_status': stack['StackStatus'], 'outputs': outputs,
        'rds': {key: database.get(key) for key in ['Engine', 'EngineVersion', 'DBInstanceStatus', 'StorageEncrypted',
                 'PubliclyAccessible', 'BackupRetentionPeriod', 'PreferredBackupWindow', 'LatestRestorableTime', 'VPCSecurityGroups']},
        'rds_snapshots': [{'type': item['SnapshotType'], 'status': item['Status'], 'encrypted': item['Encrypted'],
                          'created': item.get('SnapshotCreateTime')} for item in session.client('rds').describe_db_snapshots(DBInstanceIdentifier=outputs['DatabaseId'])['DBSnapshots']],
        'gateway_stage': gateway.get_stage(ApiId=api_id, StageName='$default'),
        's3': {'encryption': s3.get_bucket_encryption(Bucket=bucket)['ServerSideEncryptionConfiguration'],
               'public_access': s3.get_public_access_block(Bucket=bucket)['PublicAccessBlockConfiguration'],
               'versioning': s3.get_bucket_versioning(Bucket=bucket).get('Status'),
               'objects': [{'key': item['Key'], 'bytes': item['Size']} for item in s3.list_objects_v2(Bucket=bucket, Prefix='static/', MaxKeys=5).get('Contents', [])]},
    }
    # No exportar Integration.RequestParameters: incluye la cabecera secreta de origen.
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, default=str), encoding='utf-8')
    print('Configuraciones exportadas. Revisar identificadores antes de compartir.')


if __name__ == '__main__':
    main()
