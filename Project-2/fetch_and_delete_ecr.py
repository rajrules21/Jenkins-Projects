import os
import sys
import boto3
from botocore.exceptions import ClientError


def fetch_and_delete_ecr(repository_name: str, region_name: str, ecr_client=None) -> bool:
    """Delete the target ECR repository if it exists; skip cleanly if missing."""
    client = ecr_client or boto3.client("ecr", region_name=region_name)

    try:
        response = client.describe_repositories(repositoryNames=[repository_name])
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "RepositoryNotFoundException":
            print(f"ECR repository '{repository_name}' not found. Skipping deletion.")
            return False
        raise

    if response.get("repositories"):
        client.delete_repository(repositoryName=repository_name, force=True)
        print(f"ECR repository '{repository_name}' deleted successfully.")
        return True

    print(f"ECR repository '{repository_name}' not found. Skipping deletion.")
    return False


def main() -> int:
    repository_name = sys.argv[1] if len(sys.argv) > 1 else os.getenv("ECR_REPO_NAME", "flask-login-app")
    region_name = sys.argv[2] if len(sys.argv) > 2 else os.getenv("AWS_DEFAULT_REGION", "ap-south-1")

    if fetch_and_delete_ecr(repository_name, region_name):
        print("ECR repository fetch and delete process completed successfully.")
    else:
        print("ECR repository deletion skipped. Proceeding to the next stage.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
