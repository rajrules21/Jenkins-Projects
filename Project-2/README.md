# Jenkins Project 2: Deploy a Python Flask Auth App to AWS ECS Fargate

An end-to-end Jenkins DevSecOps CI/CD pipeline that tests a **Python Flask** Login/Registration application, idempotently provisions **Amazon ECR** and **AWS ECS Fargate** infrastructure with **Boto3**, gates container images with **Trivy (`0.76.2`)**, and rolls out updated task definitions automatically.

---

## Architecture Overview

### Topology View
![Project 2 Jenkins ECS Fargate Topology](./docs/architecture-drawio-style.png)

### Workflow Summary Diagram
![Project 2 Jenkins ECS Fargate Workflow](./Jenkins-CICD-Project-2.jpg)

---

## Directory Structure

```text
Project-2/
├── docs/
│   ├── architecture-drawio-style.png      # Topology diagram (Jenkins Agent, Trivy, ECR, VPC, ECS Fargate)
│   └── architecture-drawio-style.svg      # Editable vector source for topology diagram
├── static/
│   └── style.css                          # Frontend stylesheet for login and registration forms
├── templates/
│   ├── index.html                         # Post-login dashboard template
│   ├── login.html                         # User login form template
│   └── register.html                      # User registration form template
├── Dockerfile                             # Non-root python:3.12-slim image with /health HEALTHCHECK
├── Jenkins-CICD-Project-2.jpg             # Original overview flow diagram
├── Jenkinsfile                            # Checkout -> unittest -> ECR -> Build -> Trivy 0.76.2 -> Push -> ECS Fargate
├── README.md                              # Project documentation, diagrams, and directory layout
├── app.py                                 # Flask auth app (werkzeug password hashing, regex validation, SQLite)
├── create_ecr.py                          # Idempotent Boto3 ECR repository provisioning (scanOnPush=True)
├── create_ecs_cluster.py                  # Boto3 ECS Fargate cluster, task definition & service updater
├── fetch_and_delete_ecr.py                # Optional Boto3 ECR repository cleanup script
└── requirements.txt                       # Flask >=3.1.3, gunicorn >=25.0.0, boto3 >=1.35.0
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Application** | Python 3.12, Flask (`>=3.1.3`), Gunicorn (`>=25.0.0`), Werkzeug password hashing, SQLite |
| **AWS Automation** | Boto3 (`>=1.35.0`), AWS CLI |
| **Container & Security** | Docker (`python:3.12-slim`, non-root `appuser`, `/health` `HEALTHCHECK`), Trivy (`aquasec/trivy:0.76.2`) |
| **Registry & Orchestration** | Amazon ECR (`scanOnPush`), AWS ECS Fargate (`awsvpc`, `256` CPU / `512` MiB) |

---

## Prerequisites & Jenkins Parameters

### Jenkins Agent & AWS Setup
- **Agent Label:** `jenkins-agent` with Docker, AWS CLI v2, and Python 3 + Boto3 installed.
- **Plugins & Credentials:** `Pipeline: AWS Steps` (`withAWS`), `aws_account_id` (Secret text), and `aws-credentials-id` (IAM credentials with ECR + ECS permissions; in production, prefer an IAM Role attached to the Jenkins EC2 agent).
- **IAM Execution Role:** An existing `ecsTaskExecutionRole` (or custom role via `ECS_EXECUTION_ROLE_NAME`) with `AmazonECSTaskExecutionRolePolicy` so Fargate tasks can pull images from ECR.

### Pipeline Parameters ([`Jenkinsfile`](./Jenkinsfile))

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `CLEANUP_ECR` | `false` | Optional: delete existing ECR repo before recreating it. |
| `AWS_DEFAULT_REGION` | `ap-south-1` | Target AWS region for ECR and ECS Fargate. |
| `ECR_REPO` | `flask-login-app` | Amazon ECR repository name. |
| `ECS_SUBNETS` | `""` | Comma-separated VPC subnet IDs (Deploy stage runs only when set). |
| `ECS_SECURITY_GROUPS` | `""` | Comma-separated Security Group IDs allowing TCP `5000`. |
| `ECS_EXECUTION_ROLE_NAME` | `ecsTaskExecutionRole` | IAM execution role name for Fargate tasks. |
| `TRIVY_SEVERITY` | `CRITICAL,HIGH` | Vulnerability severities that fail the Trivy gate. |

---

## Pipeline Stages (`Jenkinsfile`)
1. **Checkout & Unit Tests:** Runs `tests/test_jenkins_projects.py` covering `/register`, `/login`, password hashing, `/health`, and mocked Boto3 ECR/ECS helpers.
2. **Optional ECR Cleanup (`fetch_and_delete_ecr.py`):** Deletes the ECR repo if `CLEANUP_ECR=true`.
3. **Ensure ECR Repository (`create_ecr.py`):** Idempotently creates the ECR repository with `scanOnPush=True`.
4. **Build & Trivy DevSecOps Gate (`aquasec/trivy:0.76.2`):** Builds the non-root container and fails on unfixed `CRITICAL` or `HIGH` CVEs before pushing.
5. **Push to ECR & Deploy to ECS Fargate (`create_ecs_cluster.py`):** Pushes `:<BUILD_NUMBER>` and `:latest`, registers a new Fargate task definition (`256` CPU / `512` MiB), and creates or updates the ECS service (`forceNewDeployment=True`).

> [!NOTE]
> The container uses local SQLite (`/app/data/loginapp.db`) for zero-cost single-task portfolio testing. For multi-task production HA on ECS Fargate, replace SQLite with Amazon RDS or DynamoDB and attach an Application Load Balancer + CloudWatch `awslogs` driver.

---

## Run Locally & Cost-Safe AWS Cleanup

### Local Container Test
```bash
docker build -t flask-login-app:local ./Project-2
docker run -d --name auth-local -p 5000:5000 -e FLASK_SECRET_KEY="local-dev-secret" flask-login-app:local
curl -fsS http://127.0.0.1:5000/health
docker rm -f auth-local
```

### AWS Cleanup (Avoid Ongoing Fargate Charges)
```bash
# Scale down and delete the ECS service & cluster, then remove the ECR repository
aws ecs update-service --region ap-south-1 --cluster flask-login-app-cluster --service flask-login-ecs-service --desired-count 0
aws ecs delete-service --region ap-south-1 --cluster flask-login-app-cluster --service flask-login-ecs-service --force
aws ecs delete-cluster --region ap-south-1 --cluster flask-login-app-cluster
python Project-2/fetch_and_delete_ecr.py flask-login-app ap-south-1
```
