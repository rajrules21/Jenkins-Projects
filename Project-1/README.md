# Jenkins Project 1: Deploy a Python Flask Todo App to AWS EC2

An end-to-end Jenkins CI/CD & DevSecOps pipeline that tests a **Python Flask** To-Do application, packages it into a non-root **Docker** container with a native health check, gates releases with a **Trivy (`0.76.2`)** CVE scan, pushes to **DockerHub**, and deploys to an **AWS EC2** instance over SSH.

---

## Architecture Overview

### Topology View
![Project 1 Jenkins CI/CD Topology](./docs/architecture-drawio-style.png)

### Workflow Summary Diagram
![Project 1 Jenkins CI/CD Workflow](./Jenkins-CICD-Project-1.jpg)

---

## Directory Structure

```text
Project-1/
├── docs/
│   ├── architecture-drawio-style.png      # Topology architecture diagram (AWS VPC, EC2, DockerHub, Trivy)
│   └── architecture-drawio-style.svg      # Editable vector source for topology diagram
├── templates/
│   └── index.html                         # Jinja2 HTML template for the To-Do list UI
├── Dockerfile                             # Non-root python:3.12-slim container with /health HEALTHCHECK
├── Jenkins-CICD-Project-1.jpg             # Original overview flow diagram
├── Jenkinsfile                            # Checkout -> unittest -> Docker build -> Trivy -> DockerHub -> EC2 SSH
├── Project-1.txt                          # Supplemental project notes
├── README.md                              # Project documentation, diagrams, and directory layout
├── app.py                                 # Flask application (/, /health, /add, /delete)
└── requirements.txt                       # Pinned runtime ranges (Flask >=3.1.3, gunicorn >=25.0.0)
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Application** | Python 3.12, Flask (`>=3.1.3`), Gunicorn (`>=25.0.0`), Jinja2 |
| **Containerization** | Docker (`python:3.12-slim`, non-root `appuser`, `/health` `HEALTHCHECK`) |
| **CI/CD & DevSecOps** | Jenkins Declarative Pipeline, Trivy (`aquasec/trivy:0.76.2`), GitHub Actions CI |
| **Registry & Hosting** | DockerHub, AWS EC2 (VPC Public Subnet, Security Group ports `80` & `22`) |

---

## Prerequisites & Jenkins Parameters

### Target EC2 & Jenkins Setup
- **Jenkins Agent:** Docker engine + Python 3 + `ssh` client installed.
- **Target EC2 Host:** Docker installed and running (`usermod -aG docker <ssh-user>`), with Security Group inbound rules allowing TCP `80` (public HTTP) and TCP `22` (SSH from Jenkins).
- **Jenkins Credentials:** `docker-hub-credentials-id` (Username/Password) and `my-app-server-ssh-id` (SSH Username with private key).

### Pipeline Parameters ([`Jenkinsfile`](./Jenkinsfile))

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `EC2_HOST` | `""` | Public IP or DNS name of target EC2 (Deploy stage is skipped if empty). |
| `IMAGE_NAME` | `flask-todo-app` | Docker image repository name on DockerHub. |
| `DOCKER_HUB_CREDENTIALS_ID` | `docker-hub-credentials-id` | Jenkins credential ID for DockerHub login. |
| `EC2_SSH_CREDENTIALS_ID` | `my-app-server-ssh-id` | Jenkins SSH private key credential ID for EC2. |
| `TRIVY_SEVERITY` | `CRITICAL,HIGH` | Vulnerability severities that fail the Trivy gate. |

---

## Pipeline Stages (`Jenkinsfile`)
1. **Checkout:** Clones the `main` branch from GitHub.
2. **Test:** Installs `Project-1/requirements.txt` and runs `python3 -m unittest tests/test_jenkins_projects.py -v`.
3. **Build Docker Image:** Builds a non-root `python:3.12-slim` image running `gunicorn` (`2` workers on port `5000`).
4. **Scan Docker Image (`Trivy 0.76.2`):** Scans the built image and fails on unfixed `CRITICAL` or `HIGH` CVEs before publishing.
5. **Push Docker Image:** Authenticates with `--password-stdin` and pushes `:<BUILD_NUMBER>` and `:latest` tags to DockerHub.
6. **Deploy to AWS EC2:** Connects via SSH (`EC2_HOST`), pulls the new image tag, replaces any existing `flask-todo-app` container, and starts it with `--restart unless-stopped -p 80:5000`.

---

## Run & Verify Locally

```bash
# Run with Docker
docker build -t flask-todo-app:local ./Project-1
docker run -d --name todo-local -p 5000:5000 flask-todo-app:local
curl -fsS http://127.0.0.1:5000/health
docker rm -f todo-local
```

### Cost-Safe Cleanup (AWS)
Once finished testing on AWS EC2, stop or terminate the EC2 instance (and delete any unused EBS volumes or Elastic IPs) to prevent ongoing charges.
