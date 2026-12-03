# Jenkins CI/CD Projects

An end-to-end **Jenkins CI/CD & DevSecOps** repository demonstrating automated unit testing, container hardening, **Trivy (`0.76.2`)** vulnerability scanning, container registry publishing (**DockerHub** & **Amazon ECR**), and deployment to **AWS EC2** and **AWS ECS Fargate**, backed by **GitHub Actions** CI.

---

## Project Comparison

| Dimension | [Project 1: Todo App → EC2](./Project-1) | [Project 2: Auth App → ECS Fargate](./Project-2) |
| :--- | :--- | :--- |
| **Application** | Python Flask (`3.1+`) + Gunicorn (`25+`) + Jinja2 | Python Flask (`3.1+`) + Gunicorn (`25+`) + SQLite + Werkzeug hashing |
| **Container Hardening** | Non-root `appuser`, `/health` `HEALTHCHECK` | Non-root `appuser`, `/health` `HEALTHCHECK`, `/app/data` DB path |
| **Security Gate** | Trivy `0.76.2` (`CRITICAL,HIGH`, `--ignore-unfixed`) | Trivy `0.76.2` (`CRITICAL,HIGH`, `--ignore-unfixed`) + ECR `scanOnPush` |
| **Container Registry** | DockerHub | Amazon ECR (provisioned idempotently via Boto3) |
| **Compute Target** | AWS EC2 Docker host (SSH deploy) | AWS ECS Fargate (serverless tasks via Boto3 `awsvpc`) |
| **GitHub Actions CI** | `compileall` + `unittest` on PR / `main` | `compileall` + `unittest` (incl. mocked Boto3 ECR/ECS) |

---

## Repository Structure

```text
Jenkins-Projects/
├── .github/
│   └── workflows/
│       └── ci.yml                             # GitHub Actions CI: syntax check & unittest suite (v7 actions)
├── .gitignore                                 # Ignore virtualenvs, caches, SQLite DBs, secrets, and scan files
├── README.md                                  # Portfolio overview, comparison matrix, and setup guide
├── notes.txt                                  # Quick reference notes for Jenkins, GitHub, and AWS credentials
├── tests/
│   └── test_jenkins_projects.py               # Unit tests for Project-1, Project-2, and Boto3 AWS scripts
├── Project-1/                                 # Flask Todo App -> Trivy -> DockerHub -> AWS EC2
│   ├── docs/
│   │   ├── architecture-drawio-style.png      # Topology architecture diagram
│   │   └── architecture-drawio-style.svg      # Editable vector source for topology diagram
│   ├── templates/index.html                   # Jinja2 Todo UI template
│   ├── Dockerfile                             # Non-root Python 3.12 container with /health HEALTHCHECK
│   ├── Jenkins-CICD-Project-1.jpg             # Original overview flow diagram
│   ├── Jenkinsfile                            # Declarative pipeline with Trivy CVE gate & EC2 SSH deploy
│   ├── Project-1.txt                          # Original project notes
│   ├── README.md                              # Project-1 setup, diagram, parameters, and run guide
│   ├── app.py                                 # Flask Todo application (/health, /, /add, /delete)
│   └── requirements.txt                       # Flask >=3.1.3, gunicorn >=25.0.0
└── Project-2/                                 # Flask Auth App -> Trivy -> Amazon ECR -> AWS ECS Fargate
    ├── docs/
    │   ├── architecture-drawio-style.png      # Topology architecture diagram
    │   └── architecture-drawio-style.svg      # Editable vector source for topology diagram
    ├── static/style.css                       # Auth UI styling
    ├── templates/                             # Jinja2 templates (index.html, login.html, register.html)
    ├── Dockerfile                             # Non-root Python 3.12 container with /health HEALTHCHECK
    ├── Jenkins-CICD-Project-2.jpg             # Original overview flow diagram
    ├── Jenkinsfile                            # Declarative pipeline with Trivy 0.76.2, ECR & ECS Fargate deploy
    ├── README.md                              # Project-2 setup, diagram, parameters, and run guide
    ├── app.py                                 # Flask Login/Registration app with hashed passwords & SQLite
    ├── create_ecr.py                          # Idempotent Boto3 ECR repository provisioning (scanOnPush)
    ├── create_ecs_cluster.py                  # Boto3 ECS Fargate cluster, task definition & service rollout
    ├── fetch_and_delete_ecr.py                # Optional Boto3 ECR cleanup helper
    └── requirements.txt                       # Flask >=3.1.3, gunicorn >=25.0.0, boto3 >=1.35.0
```

---

## Shared Jenkins Prerequisites

To execute the `Jenkinsfile` pipelines against live AWS infrastructure, configure the following on your Jenkins controller/agent (see also [`notes.txt`](./notes.txt)):

1. **Plugins:** `Git`, `Docker Pipeline`, `SSH Agent` (Project 1), and `Pipeline: AWS Steps` + `AWS CLI` (Project 2).
2. **Jenkins Credentials:**
   - `docker-hub-credentials-id` (Username/Password) — DockerHub account for Project 1.
   - `my-app-server-ssh-id` (SSH Username with private key) — Target EC2 SSH key for Project 1.
   - `aws-credentials-id` (Username/Password carrying `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`, or prefer an IAM Instance Profile on the Jenkins EC2 agent) — AWS credentials for Project 2.
   - `aws_account_id` (Secret text) — 12-digit AWS account ID for ECR URI construction.
3. **GitHub Webhook (Optional):** Point `<jenkins-url>/github-webhook/` at push events on `main` to auto-trigger builds.

---

## Local Verification (No AWS Account Required)

Run the full syntax check and unit test suite locally:
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate | Windows: .\.venv\Scripts\Activate.ps1
pip install -r Project-1/requirements.txt -r Project-2/requirements.txt
python -m compileall -q Project-1 Project-2 tests
python -m unittest discover -s tests -v
```
