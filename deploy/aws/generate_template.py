"""Genera CloudFormation JSON reproducible. No crea recursos ni incurre en gastos."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = {}


def ref(name):
    return {'Ref': name}


def get(name, attribute):
    return {'Fn::GetAtt': [name, attribute]}


def sub(value):
    return {'Fn::Sub': value}


def add(name, kind, **properties):
    R[name] = {'Type': kind, 'Properties': properties}


def generate():
    R.clear()
    add('Vpc', 'AWS::EC2::VPC', CidrBlock='10.42.0.0/16', EnableDnsHostnames=True, EnableDnsSupport=True)
    add('InternetGateway', 'AWS::EC2::InternetGateway')
    add('GatewayAttachment', 'AWS::EC2::VPCGatewayAttachment', VpcId=ref('Vpc'), InternetGatewayId=ref('InternetGateway'))
    add('PublicRoutes', 'AWS::EC2::RouteTable', VpcId=ref('Vpc'))
    add('InternetRoute', 'AWS::EC2::Route', RouteTableId=ref('PublicRoutes'), DestinationCidrBlock='0.0.0.0/0', GatewayId=ref('InternetGateway'))
    R['InternetRoute']['DependsOn'] = 'GatewayAttachment'
    for name, cidr, az, public in [('PublicA', '10.42.0.0/24', 0, True), ('PublicB', '10.42.1.0/24', 1, True),
                                   ('PrivateA', '10.42.10.0/24', 0, False), ('PrivateB', '10.42.11.0/24', 1, False)]:
        add(name, 'AWS::EC2::Subnet', VpcId=ref('Vpc'), CidrBlock=cidr, MapPublicIpOnLaunch=public,
            AvailabilityZone={'Fn::Select': [az, {'Fn::GetAZs': ''}]})
        if public:
            add(name+'Routes', 'AWS::EC2::SubnetRouteTableAssociation', SubnetId=ref(name), RouteTableId=ref('PublicRoutes'))
    add('FrontendSG', 'AWS::EC2::SecurityGroup', GroupDescription='HTML solo desde CloudFront', VpcId=ref('Vpc'),
        SecurityGroupIngress=[{'IpProtocol': 'tcp', 'FromPort': 80, 'ToPort': 80, 'SourcePrefixListId': ref('CloudFrontPrefixList')}])
    add('LinkSG', 'AWS::EC2::SecurityGroup', GroupDescription='ENI de API Gateway VPC Link', VpcId=ref('Vpc'))
    add('BalancerSG', 'AWS::EC2::SecurityGroup', GroupDescription='NLB privado solo desde VPC Link', VpcId=ref('Vpc'),
        SecurityGroupIngress=[{'IpProtocol': 'tcp', 'FromPort': 80, 'ToPort': 80, 'SourceSecurityGroupId': ref('LinkSG')}])
    add('BackendSG', 'AWS::EC2::SecurityGroup', GroupDescription='API solo desde NLB privado', VpcId=ref('Vpc'),
        SecurityGroupIngress=[{'IpProtocol': 'tcp', 'FromPort': 80, 'ToPort': 80, 'SourceSecurityGroupId': ref('BalancerSG')}])
    add('DatabaseSG', 'AWS::EC2::SecurityGroup', GroupDescription='PostgreSQL solo desde backend', VpcId=ref('Vpc'),
        SecurityGroupIngress=[{'IpProtocol': 'tcp', 'FromPort': 5432, 'ToPort': 5432, 'SourceSecurityGroupId': ref('BackendSG')}])
    add('DbSubnets', 'AWS::RDS::DBSubnetGroup', DBSubnetGroupDescription='RDS sin acceso publico', SubnetIds=[ref('PrivateA'), ref('PrivateB')])
    # AWS elige una versión disponible con su grupo de parámetros compatible.
    # El cliente exige TLS verify-full; no depende de una versión menor retirada.
    add('Database', 'AWS::RDS::DBInstance', Engine='postgres', DBInstanceClass='db.t4g.micro', DBName='dulce_arte',
        MasterUsername='dulce_owner', ManageMasterUserPassword=True, AllocatedStorage='20', StorageType='gp3',
        StorageEncrypted=True, PubliclyAccessible=False, MultiAZ=False, BackupRetentionPeriod=7,
        PreferredBackupWindow='04:00-04:30', PreferredMaintenanceWindow='sun:05:00-sun:05:30',
        DBSubnetGroupName=ref('DbSubnets'),
        VPCSecurityGroups=[ref('DatabaseSG')], AutoMinorVersionUpgrade=True,
        EnableCloudwatchLogsExports=['postgresql'], CopyTagsToSnapshot=True)
    # Evita que una eliminación accidental de la pila destruya los datos.
    R['Database'].update(DeletionPolicy='Snapshot', UpdateReplacePolicy='Snapshot')
    for name in ['AppSecret', 'OriginSecret']:
        add(name, 'AWS::SecretsManager::Secret', GenerateSecretString={'SecretStringTemplate': '{}', 'GenerateStringKey': 'key',
                                                                     'PasswordLength': 64, 'ExcludePunctuation': True})
    add('Assets', 'AWS::S3::Bucket',
        BucketEncryption={'ServerSideEncryptionConfiguration': [{'ServerSideEncryptionByDefault': {'SSEAlgorithm': 'AES256'}}]},
        PublicAccessBlockConfiguration={'BlockPublicAcls': True, 'IgnorePublicAcls': True, 'BlockPublicPolicy': True, 'RestrictPublicBuckets': True},
        OwnershipControls={'Rules': [{'ObjectOwnership': 'BucketOwnerEnforced'}]}, VersioningConfiguration={'Status': 'Enabled'})
    R['Assets'].update(DeletionPolicy='Retain', UpdateReplacePolicy='Retain')
    add('InstanceRole', 'AWS::IAM::Role',
        AssumeRolePolicyDocument={'Version': '2012-10-17', 'Statement': [{'Effect': 'Allow', 'Principal': {'Service': 'ec2.amazonaws.com'}, 'Action': 'sts:AssumeRole'}]},
        ManagedPolicyArns=[sub('arn:${AWS::Partition}:iam::aws:policy/AmazonSSMManagedInstanceCore')],
        Policies=[{'PolicyName': 'DulceRuntime', 'PolicyDocument': {'Version': '2012-10-17', 'Statement': [
            {'Effect': 'Allow', 'Action': ['secretsmanager:GetSecretValue'], 'Resource': [ref('AppSecret'), ref('OriginSecret')]},
            {'Effect': 'Allow', 'Action': ['s3:ListBucket'], 'Resource': [get('Assets', 'Arn')]},
            {'Effect': 'Allow', 'Action': ['s3:GetObject', 's3:PutObject'], 'Resource': [sub('${Assets.Arn}/static/*')]},
        ]}}])
    add('BootstrapPolicy', 'AWS::IAM::Policy', PolicyName='DulceBootstrapOnly', Roles=[ref('InstanceRole')],
        PolicyDocument={'Version': '2012-10-17', 'Statement': [{'Effect': 'Allow', 'Action': 'secretsmanager:GetSecretValue',
                                                              'Resource': get('Database', 'MasterUserSecret.SecretArn')}]})
    R['BootstrapPolicy']['Condition'] = 'BootstrapEnabled'
    add('InstanceProfile', 'AWS::IAM::InstanceProfile', Roles=[ref('InstanceRole')])
    add('FrontendRole', 'AWS::IAM::Role',
        AssumeRolePolicyDocument={'Version': '2012-10-17', 'Statement': [{'Effect': 'Allow', 'Principal': {'Service': 'ec2.amazonaws.com'}, 'Action': 'sts:AssumeRole'}]},
        ManagedPolicyArns=[sub('arn:${AWS::Partition}:iam::aws:policy/AmazonSSMManagedInstanceCore')])
    add('FrontendProfile', 'AWS::IAM::InstanceProfile', Roles=[ref('FrontendRole')])
    # Sin SSH ni claves persistentes. Administración mediante SSM.
    for name, sg, role in [('Frontend', 'FrontendSG', 'frontend'), ('Backend', 'BackendSG', 'backend')]:
        userdata = '''#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv python3-pip nginx git curl
git clone "${SourceRepository}" /srv/dulce_arte
cd /srv/dulce_arte
git checkout "${SourceRef}"
python3 -m venv .venv
.venv/bin/pip install -r requirements-eva4.txt
'''
        if role == 'frontend':
            userdata += '''.venv/bin/python scripts/build_frontend.py
cp frontend/nginx.conf /etc/nginx/sites-available/dulce
ln -sf /etc/nginx/sites-available/dulce /etc/nginx/sites-enabled/default
nginx -t
systemctl restart nginx
'''
        else:
            userdata += '''install -d -m 750 /etc/dulce_arte
curl --fail --proto '=https' --tlsv1.2 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem -o /etc/dulce_arte/global-bundle.pem
cat > /etc/dulce_arte/bootstrap.json <<'JSON'
{"region":"${AWS::Region}","db_host":"${Database.Endpoint.Address}","db_secret":"${Database.MasterUserSecret.SecretArn}","app_secret":"${AppSecret}","origin_secret":"${OriginSecret}","bucket":"${Assets}"}
JSON
chmod 600 /etc/dulce_arte/bootstrap.json
.venv/bin/python deploy/aws/bootstrap_backend.py
cp deploy/aws/backend-nginx.conf /etc/nginx/sites-available/dulce
ln -sf /etc/nginx/sites-available/dulce /etc/nginx/sites-enabled/default
nginx -t
systemctl restart nginx
# Activar la API con configure_backend.py después de conocer el dominio CloudFront.
'''
        add(name, 'AWS::EC2::Instance', ImageId=ref('UbuntuAmi'), InstanceType='t3.micro',
            IamInstanceProfile=ref('FrontendProfile' if role == 'frontend' else 'InstanceProfile'), SubnetId=ref('PublicA'), SecurityGroupIds=[ref(sg)],
            MetadataOptions={'HttpTokens': 'required', 'HttpEndpoint': 'enabled'},
            BlockDeviceMappings=[{'DeviceName': '/dev/sda1', 'Ebs': {'VolumeSize': 12, 'VolumeType': 'gp3', 'Encrypted': True, 'DeleteOnTermination': True}}],
            Tags=[{'Key': 'Name', 'Value': sub('${AWS::StackName}-'+role)}], UserData={'Fn::Base64': sub(userdata)})
        R[name]['DependsOn'] = ['InternetRoute', 'PublicARoutes'] + (['BootstrapPolicy'] if role == 'backend' else [])
        # DependsOn no admite recursos condicionales omitidos: se retira al revocar bootstrap.
        if role == 'backend':
            R[name]['DependsOn'] = ['InternetRoute', 'PublicARoutes']
    add('Balancer', 'AWS::ElasticLoadBalancingV2::LoadBalancer', Scheme='internal', Type='network',
        Subnets=[ref('PrivateA'), ref('PrivateB')], SecurityGroups=[ref('BalancerSG')])
    add('Target', 'AWS::ElasticLoadBalancingV2::TargetGroup', VpcId=ref('Vpc'), Port=80, Protocol='TCP',
        TargetType='instance', HealthCheckProtocol='TCP', Targets=[{'Id': ref('Backend'), 'Port': 80}])
    add('Listener', 'AWS::ElasticLoadBalancingV2::Listener', LoadBalancerArn=ref('Balancer'), Port=80, Protocol='TCP',
        DefaultActions=[{'Type': 'forward', 'TargetGroupArn': ref('Target')}])
    add('Api', 'AWS::ApiGatewayV2::Api', Name=sub('${AWS::StackName}-api'), ProtocolType='HTTP')
    add('VpcLink', 'AWS::ApiGatewayV2::VpcLink', Name=sub('${AWS::StackName}-link'), SubnetIds=[ref('PrivateA'), ref('PrivateB')], SecurityGroupIds=[ref('LinkSG')])
    add('Integration', 'AWS::ApiGatewayV2::Integration', ApiId=ref('Api'), IntegrationType='HTTP_PROXY',
        IntegrationMethod='ANY', IntegrationUri=ref('Listener'), ConnectionType='VPC_LINK', ConnectionId=ref('VpcLink'),
        PayloadFormatVersion='1.0', RequestParameters={
            'overwrite:path': '$request.path',
            'overwrite:header.x-dulce-origin': sub('{{resolve:secretsmanager:${OriginSecret}:SecretString:key}}')})
    for name, route in [('ApiRoute', 'ANY /api/{proxy+}'), ('HealthRoute', 'GET /api/health')]:
        add(name, 'AWS::ApiGatewayV2::Route', ApiId=ref('Api'), RouteKey=route, Target=sub('integrations/${Integration}'))
    add('ApiLog', 'AWS::Logs::LogGroup', RetentionInDays=7)
    add('Stage', 'AWS::ApiGatewayV2::Stage', ApiId=ref('Api'), StageName='$default', AutoDeploy=True,
        DefaultRouteSettings={'ThrottlingRateLimit': 20, 'ThrottlingBurstLimit': 40, 'DetailedMetricsEnabled': True},
        RouteSettings={'GET /api/health': {'ThrottlingRateLimit': 2, 'ThrottlingBurstLimit': 5, 'DetailedMetricsEnabled': True}},
        AccessLogSettings={'DestinationArn': get('ApiLog', 'Arn'),
                           'Format': '{"requestId":"$context.requestId","status":"$context.status","latency":"$context.responseLatency"}'})
    R['Stage']['DependsOn'] = ['ApiRoute', 'HealthRoute']
    add('Oac', 'AWS::CloudFront::OriginAccessControl', OriginAccessControlConfig={
        'Name': sub('${AWS::StackName}-assets'), 'OriginAccessControlOriginType': 's3', 'SigningBehavior': 'always', 'SigningProtocol': 'sigv4'})
    no_cache = '4135ea2d-6df8-44a3-9df3-4b5a84be39ad'
    optimized = '658327ea-f89d-4fab-a63d-7e88639e58f6'
    all_except_host = 'b689b0a8-53d0-40ab-baf2-68738e2966ac'
    add('Distribution', 'AWS::CloudFront::Distribution', DistributionConfig={
        'Enabled': True, 'HttpVersion': 'http2', 'DefaultRootObject': 'index.html', 'PriceClass': 'PriceClass_100',
        'ViewerCertificate': {'CloudFrontDefaultCertificate': True},
        'Origins': [
            {'Id': 'frontend', 'DomainName': get('Frontend', 'PublicDnsName'), 'CustomOriginConfig': {'OriginProtocolPolicy': 'http-only', 'HTTPPort': 80}},
            {'Id': 'api', 'DomainName': sub('${Api}.execute-api.${AWS::Region}.${AWS::URLSuffix}'),
             'CustomOriginConfig': {'OriginProtocolPolicy': 'https-only', 'HTTPSPort': 443, 'OriginSSLProtocols': ['TLSv1.2']}},
            {'Id': 'assets', 'DomainName': get('Assets', 'RegionalDomainName'), 'OriginAccessControlId': ref('Oac'), 'S3OriginConfig': {'OriginAccessIdentity': ''}},
        ],
        'DefaultCacheBehavior': {'TargetOriginId': 'frontend', 'ViewerProtocolPolicy': 'redirect-to-https', 'CachePolicyId': no_cache, 'Compress': True},
        'CacheBehaviors': [
            {'PathPattern': '/api/*', 'TargetOriginId': 'api', 'ViewerProtocolPolicy': 'https-only', 'CachePolicyId': no_cache,
             'OriginRequestPolicyId': all_except_host, 'AllowedMethods': ['GET', 'HEAD', 'OPTIONS', 'PUT', 'POST', 'PATCH', 'DELETE'], 'Compress': True},
            {'PathPattern': '/static/*', 'TargetOriginId': 'assets', 'ViewerProtocolPolicy': 'redirect-to-https', 'CachePolicyId': optimized, 'Compress': True},
        ]})
    add('SecurityHeaders', 'AWS::CloudFront::ResponseHeadersPolicy', ResponseHeadersPolicyConfig={
        'Name': sub('${AWS::StackName}-security'),
        'SecurityHeadersConfig': {
            'StrictTransportSecurity': {'AccessControlMaxAgeSec': 31536000, 'IncludeSubdomains': True, 'Preload': False, 'Override': True},
            'ContentTypeOptions': {'Override': True},
            'FrameOptions': {'FrameOption': 'DENY', 'Override': True},
            'ReferrerPolicy': {'ReferrerPolicy': 'same-origin', 'Override': True},
        },
        'CustomHeadersConfig': {'Items': [{'Header': 'Permissions-Policy', 'Value': 'camera=(self), microphone=(), geolocation=()', 'Override': True}]},
        'RemoveHeadersConfig': {'Items': [{'Header': 'Server'}]},
    })
    distribution = R['Distribution']['Properties']['DistributionConfig']
    for behavior in [distribution['DefaultCacheBehavior'], *distribution['CacheBehaviors']]:
        behavior['ResponseHeadersPolicyId'] = ref('SecurityHeaders')
    add('AssetsPolicy', 'AWS::S3::BucketPolicy', Bucket=ref('Assets'), PolicyDocument={'Version': '2012-10-17', 'Statement': [
        {'Sid': 'DenyHttp', 'Effect': 'Deny', 'Principal': '*', 'Action': 's3:*', 'Resource': [get('Assets', 'Arn'), sub('${Assets.Arn}/*')], 'Condition': {'Bool': {'aws:SecureTransport': 'false'}}},
        {'Sid': 'CloudFrontOnly', 'Effect': 'Allow', 'Principal': {'Service': 'cloudfront.amazonaws.com'}, 'Action': 's3:GetObject',
         'Resource': sub('${Assets.Arn}/static/*'), 'Condition': {'StringEquals': {'AWS:SourceArn': sub('arn:${AWS::Partition}:cloudfront::${AWS::AccountId}:distribution/${Distribution}')}}},
    ]})
    add('Alerts', 'AWS::SNS::Topic')
    add('AlertsPolicy', 'AWS::SNS::TopicPolicy', Topics=[ref('Alerts')], PolicyDocument={'Version': '2012-10-17', 'Statement': [
        {'Effect': 'Allow', 'Principal': {'Service': 'cloudwatch.amazonaws.com'}, 'Action': 'sns:Publish', 'Resource': ref('Alerts'),
         'Condition': {'StringEquals': {'aws:SourceAccount': ref('AWS::AccountId')}}}]})
    add('CpuAlarm', 'AWS::CloudWatch::Alarm', AlarmDescription='CPU backend mayor que 80% durante 10 minutos',
        Namespace='AWS/EC2', MetricName='CPUUtilization', Dimensions=[{'Name': 'InstanceId', 'Value': ref('Backend')}],
        Statistic='Average', Period=300, EvaluationPeriods=2, Threshold=80, ComparisonOperator='GreaterThanThreshold',
        TreatMissingData='notBreaching', AlarmActions=[ref('Alerts')])
    outputs = {name: {'Value': value} for name, value in {
        'FrontendUrl': sub('https://${Distribution.DomainName}'),
        'ApiUrl': sub('https://${Api}.execute-api.${AWS::Region}.${AWS::URLSuffix}'),
        'FrontendInstance': ref('Frontend'), 'BackendInstance': ref('Backend'), 'DatabaseId': ref('Database'),
        'AssetsBucket': ref('Assets'), 'DistributionId': ref('Distribution'), 'AlertsTopic': ref('Alerts'),
    }.items()}
    return {'AWSTemplateFormatVersion': '2010-09-09', 'Description': 'Dulce Arte EVA4 - revisar costos y permisos antes de crear',
            'Parameters': {
                'UbuntuAmi': {'Type': 'AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>',
                              'Default': '/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id',
                              'Description': 'Ubuntu 24.04 LTS amd64 oficial, resuelto por SSM'},
                'CloudFrontPrefixList': {'Type': 'String', 'AllowedPattern': 'pl-[a-f0-9]+', 'Description': 'com.amazonaws.global.cloudfront.origin-facing'},
                'SourceRepository': {'Type': 'String', 'Default': 'https://github.com/AmandaAZ04/dulce_arte_eva4.git', 'AllowedPattern': 'https://github.com/AmandaAZ04/dulce_arte_eva4[.]git'},
                'SourceRef': {'Type': 'String', 'AllowedPattern': '[a-f0-9]{40}', 'Description': 'Commit exacto revisado y publicado'},
                'BootstrapDatabase': {'Type': 'String', 'AllowedValues': ['true', 'false'], 'Default': 'true'},
            }, 'Conditions': {'BootstrapEnabled': {'Fn::Equals': [ref('BootstrapDatabase'), 'true']}},
            'Resources': R.copy(), 'Outputs': outputs}


if __name__ == '__main__':
    template = generate()
    path = HERE / 'cloudformation.json'
    path.write_text(json.dumps(template, indent=2), encoding='utf-8')
    print(f'{len(template["Resources"])} recursos definidos. No se han creado servicios AWS.')
