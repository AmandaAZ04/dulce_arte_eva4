"""Ampliación opcional: EventBridge Scheduler rate(7 hours) -> Lambda -> snapshot.

No sustituye los backups automáticos ni PITR de RDS. No borra respaldos.
Requiere una política de retención adicional antes de habilitarlo permanentemente.
"""
import os
from datetime import datetime, timezone
import boto3


def lambda_handler(event, context):
    database = os.environ['DB_INSTANCE_IDENTIFIER']
    identifier = f'dulce-7h-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}'
    result = boto3.client('rds').create_db_snapshot(DBInstanceIdentifier=database, DBSnapshotIdentifier=identifier,
                                                   Tags=[{'Key': 'Purpose', 'Value': 'EVA4-7hours'}])
    return {'snapshot': result['DBSnapshot']['DBSnapshotIdentifier'], 'status': 'requested'}
