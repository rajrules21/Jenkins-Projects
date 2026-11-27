import os
import sys
import boto3
from botocore.exceptions import ClientError


def ensure_ecr_repository(repository_name: str, region_name: str, ecr_client=None) -> str:
    """Create the ECR repository if absent, or return the existing repository ARN."""
    client = ecr_client or boto3.client("ecr", region_name=region_name)

    try:
        existing = client.describe_repositories(repositoryNames=[repository_name])
        repos = existing.get("repositories", [])
        if repos:
            arn = repos[0]["repositoryArn"]
            print(f"ECR repository '{repository_name}' already exists: {arn}")
            return arn
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "RepositoryNotFoundException":
            raise

    response = client.create_repository(
        repositoryName=repository_name,
        imageScanningConfiguration={"scanOnPush": True},
        tags=[{"Key": "project", "Value": repository_name}],
    )
    arn = response["repository"]["repositoryArn"]
    print(f"ECR repository '{repository_name}' created successfully: {arn}")
    return arn


def main() -> int:
    repository_name = sys.argv[1] if len(sys.argv) > 1 else os.getenv("ECR_REPO_NAME", "flask-login-app")
    region_name = sys.argv[2] if len(sys.argv) > 2 else os.getenv("AWS_DEFAULT_REGION", "ap-south-1")

    arn = ensure_ecr_repository(repository_name, region_name)
    print(f"Repository ARN: {arn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
