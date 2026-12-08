"""Generate an isolated, network-only CloudFormation foundation with no paid resources.

No EC2 instances, NAT gateways, public IPs, interface endpoints, databases, logs,
or vendor subscriptions are created. Native application deployment is a separate
reviewed stage that requires authenticated AWS access, image entitlements, and a
verified credit/cost decision. This foundation alone is not a working BAS range.
"""

import argparse
from pathlib import Path

from content import write_json


def template():
    resources = {
        "LabVpc": {
            "Type": "AWS::EC2::VPC",
            "Properties": {
                "CidrBlock": "10.77.0.0/16",
                "EnableDnsSupport": True,
                "EnableDnsHostnames": True,
                "Tags": [{"Key": "Purpose", "Value": "aiq-disposable-lab"}],
            },
        },
        "PrivateSubnet": {
            "Type": "AWS::EC2::Subnet",
            "Properties": {
                "VpcId": {"Ref": "LabVpc"},
                "CidrBlock": "10.77.1.0/24",
                "MapPublicIpOnLaunch": False,
            },
        },
        "PrivateRoutes": {
            "Type": "AWS::EC2::RouteTable",
            "Properties": {"VpcId": {"Ref": "LabVpc"}},
        },
        "SubnetRouteAssociation": {
            "Type": "AWS::EC2::SubnetRouteTableAssociation",
            "Properties": {
                "RouteTableId": {"Ref": "PrivateRoutes"},
                "SubnetId": {"Ref": "PrivateSubnet"},
            },
        },
    }
    for role in ["Application", "Directory", "Hypervisor", "Sinkhole", "Runner"]:
        resources[role + "SecurityGroup"] = {
            "Type": "AWS::EC2::SecurityGroup",
            "Properties": {
                "VpcId": {"Ref": "LabVpc"},
                "GroupDescription": role + " disposable lab role",
                # A nonempty explicit rule suppresses AWS's default unrestricted egress.
                "SecurityGroupEgress": [{"IpProtocol": "-1", "CidrIp": "10.77.0.0/16"}],
                "SecurityGroupIngress": [],
            },
        }
    # Only the runner may probe applications; every additional native protocol
    # needs a separately reviewed source/destination rule and target allowlist.
    for group, ports in [("Application", [443]), ("Sinkhole", [443])]:
        for port in ports:
            resources[f"RunnerTo{group}{port}"] = {
                "Type": "AWS::EC2::SecurityGroupIngress",
                "Properties": {
                    "GroupId": {"Ref": group + "SecurityGroup"},
                    "IpProtocol": "tcp",
                    "FromPort": port,
                    "ToPort": port,
                    "SourceSecurityGroupId": {"Ref": "RunnerSecurityGroup"},
                },
            }
    return {
        "AWSTemplateFormatVersion": "2010-09-09",
        "Description": "AttackIQ isolated network foundation; no compute or paid services",
        "Metadata": {
            "Region": "us-east-1",
            "Profile": "personal",
            "Lifecycle": "Delete this owned stack when not in use",
            "NativeRangeStatus": "Requires images, compute cost review, agents and telemetry",
        },
        "Resources": resources,
        "Outputs": {
            "VpcId": {"Value": {"Ref": "LabVpc"}},
            "SubnetId": {"Value": {"Ref": "PrivateSubnet"}},
        },
    }


def validate_foundation(document):
    allowed = {
        "AWS::EC2::VPC",
        "AWS::EC2::Subnet",
        "AWS::EC2::RouteTable",
        "AWS::EC2::SubnetRouteTableAssociation",
        "AWS::EC2::SecurityGroup",
        "AWS::EC2::SecurityGroupIngress",
    }
    if not all(r["Type"] in allowed for r in document["Resources"].values()):
        raise ValueError("Unreviewed resource type in network foundation")
    for resource in document["Resources"].values():
        if (
            resource["Type"] == "AWS::EC2::SecurityGroup"
            and resource["Properties"]["SecurityGroupEgress"] != [
                {"IpProtocol": "-1", "CidrIp": "10.77.0.0/16"}
            ]
        ):
            raise ValueError("Network foundation must restrict security-group egress")
        if (
            resource["Type"] == "AWS::EC2::Subnet"
            and resource["Properties"]["MapPublicIpOnLaunch"] is not False
        ):
            raise ValueError("Network foundation must disable public IP assignment")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    document = template()
    validate_foundation(document)
    write_json(args.output, document)


if __name__ == "__main__":
    main()
