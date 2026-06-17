import boto3
import json

REQUIRED_TAGS = [
    "Environment",
    "Owner",
    "CostCenter",
    "Application",
    "ManagedBy"
]

org = boto3.client('organizations')

def get_accounts():

    paginator = org.get_paginator('list_accounts')

    for page in paginator.paginate():
        for account in page['Accounts']:
            yield account['Id']

def check_account(account_id):

    sts = boto3.client('sts')

    creds = sts.assume_role(
        RoleArn=f"arn:aws:iam::{account_id}:role/TagAuditRole",
        RoleSessionName="audit"
    )

    session = boto3.Session(
        aws_access_key_id=
            creds['Credentials']['AccessKeyId'],

        aws_secret_access_key=
            creds['Credentials']['SecretAccessKey'],

        aws_session_token=
            creds['Credentials']['SessionToken']
    )

    missing_resources = []
    compliant_resources = []

    ec2 = session.client("ec2")

    regions = [
        r["RegionName"]
        for r in ec2.describe_regions()["Regions"]
    ]

    for region in regions:

        tagging = session.client(
            "resourcegroupstaggingapi",
            region_name=region
        )

        paginator = tagging.get_paginator(
            "get_resources"
        )

        for page in paginator.paginate():

            for resource in page[
                "ResourceTagMappingList"
            ]:

                arn = resource["ResourceARN"]

                tags = {
                    t["Key"]: t["Value"]
                    for t in resource["Tags"]
                }

                missing = []

                for required in REQUIRED_TAGS:

                    if required not in tags:
                        missing.append(required)

                record = {
                    "account": account_id,
                    "region": region,
                    "resource": arn,
                    "missing_tags": missing
                }

                if missing:
                    missing_resources.append(record)
                else:
                    compliant_resources.append(record)

    return missing_resources, compliant_resources
