import os
import sys
import boto3


def resolve_aws_account_id(sts_client=None) -> str:
    """Return AWS account ID from AWS_ACCOUNT_ID env var or STS caller identity."""
    env_id = os.environ.get("AWS_ACCOUNT_ID", "").strip()
    if env_id:
        return env_id
    client = sts_client or boto3.client("sts")
    return client.get_caller_identity()["Account"]


def parse_csv_env(name: str) -> list[str]:
    """Parse a comma-separated environment variable and fail fast if missing."""
    raw = os.environ.get(name, "")
    values = [item.strip() for item in raw.split(",") if item.strip()]
    if not values:
        raise ValueError(f"Required environment variable '{name}' is not set or empty.")
    return values


def create_ecs_cluster(ecs_client, cluster_name: str) -> str:
    """Ensure the target ECS cluster exists and return its name."""
    response = ecs_client.create_cluster(clusterName=cluster_name)
    resolved_name = response["cluster"]["clusterName"]
    print("ECS Cluster ready:", resolved_name)
    return resolved_name


def define_task_definition(
    ecs_client,
    task_family: str,
    container_image: str,
    cpu: int,
    memory: int,
    execution_role_arn: str,
) -> str:
    """Register an ECS Fargate task definition using parameterized CPU, memory, and IAM role ARN."""
    response = ecs_client.register_task_definition(
        family=task_family,
        cpu=str(cpu),
        memory=str(memory),
        networkMode="awsvpc",
        requiresCompatibilities=["FARGATE"],
        runtimePlatform={
            "cpuArchitecture": "X86_64",
            "operatingSystemFamily": "LINUX",
        },
        executionRoleArn=execution_role_arn,
        containerDefinitions=[
            {
                "name": task_family,
                "image": container_image,
                "cpu": cpu,
                "memory": memory,
                "essential": True,
                "portMappings": [
                    {
                        "containerPort": 5000,
                        "hostPort": 5000,
                        "protocol": "tcp",
                    }
                ],
            }
        ],
    )
    arn = response["taskDefinition"]["taskDefinitionArn"]
    print("Task Definition registered:", arn)
    return arn


def create_or_update_ecs_service(
    ecs_client,
    cluster_name: str,
    service_name: str,
    task_definition_arn: str,
    desired_count: int,
    subnets: list[str],
    security_groups: list[str],
) -> str:
    """Update an active ECS service with forceNewDeployment or create it if absent."""
    described = ecs_client.describe_services(cluster=cluster_name, services=[service_name])
    active_services = [
        svc for svc in described.get("services", []) if svc.get("status") == "ACTIVE"
    ]

    if active_services:
        response = ecs_client.update_service(
            cluster=cluster_name,
            service=service_name,
            taskDefinition=task_definition_arn,
            desiredCount=desired_count,
            forceNewDeployment=True,
        )
        print("ECS Service updated:", response["service"]["serviceName"])
        return response["service"]["serviceName"]

    response = ecs_client.create_service(
        cluster=cluster_name,
        serviceName=service_name,
        taskDefinition=task_definition_arn,
        desiredCount=desired_count,
        networkConfiguration={
            "awsvpcConfiguration": {
                "subnets": subnets,
                "securityGroups": security_groups,
                "assignPublicIp": "ENABLED",
            }
        },
        launchType="FARGATE",
    )
    print("ECS Service created:", response["service"]["serviceName"])
    return response["service"]["serviceName"]


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv
    if len(args) < 9:
        print(
            "Usage: python create_ecs_cluster.py <region> <cluster_name> <task_family> "
            "<container_image> <cpu> <memory> <service_name> <desired_count>"
        )
        return 1

    region_name = args[1]
    cluster_name = args[2]
    task_family = args[3]
    container_image = args[4]
    cpu = int(args[5])
    memory = int(args[6])
    service_name = args[7]
    desired_count = int(args[8])

    subnets = parse_csv_env("ECS_SUBNETS")
    security_groups = parse_csv_env("ECS_SECURITY_GROUPS")
    role_name = os.environ.get("ECS_EXECUTION_ROLE_NAME", "ecsTaskExecutionRole").strip()
    aws_account_id = resolve_aws_account_id()
    execution_role_arn = f"arn:aws:iam::{aws_account_id}:role/{role_name}"

    ecs_client = boto3.client("ecs", region_name=region_name)

    resolved_cluster = create_ecs_cluster(ecs_client, cluster_name)
    task_def_arn = define_task_definition(
        ecs_client, task_family, container_image, cpu, memory, execution_role_arn
    )
    create_or_update_ecs_service(
        ecs_client,
        resolved_cluster,
        service_name,
        task_def_arn,
        desired_count,
        subnets,
        security_groups,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
