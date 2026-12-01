# minikube-gitops-platform

A Kubernetes platform that runs a FastAPI + PostgreSQL authentication service on a local multi-node minikube cluster. The whole stack is packaged as a Helm chart, secrets are stored safely in Git with Sealed Secrets, and CI/CD, GitOps and monitoring are being added step by step.

> **Status:** work in progress. Packaging, secrets management and a working deployment are done; CI/CD, GitOps and monitoring are next (see the [roadmap](#roadmap)).

## What it does

The application (`auth-system/`) is a complete account system:

- Sign up with email verification
- Login with JWT-based sessions and a protected dashboard
- Forgot-password and password-reset flow by email
- Argon2 password hashing
- `/health` endpoint used by Kubernetes probes
- pytest test suite (runs against in-memory SQLite, so no database is needed in CI)

## Architecture

```mermaid
flowchart LR
    user([Browser]) -->|port-forward / ingress| app

    subgraph cluster [minikube cluster, 2 nodes, namespace: auth]
        app["auth-app<br/>Deployment, 2 replicas"]
        pg[("postgres<br/>StatefulSet + PVC")]
        mail["mailpit<br/>fake SMTP + web UI"]
        job["create-tables<br/>Helm hook Job"]
        cfg[/"ConfigMap: auth-config"/]
        sec[/"Secrets: auth-secret, postgres-secret"/]
        app -->|SQL| pg
        app -->|SMTP| mail
        job -->|creates schema| pg
        cfg -.-> app
        sec -.-> app
        sec -.-> pg
    end

    ss["Sealed Secrets controller<br/>kube-system"] -->|decrypts SealedSecrets into| sec
    git[("Git repo<br/>sealed-secrets/")] -->|encrypted manifests| ss
```

## Tech stack

| Area | Tools |
|---|---|
| Application | Python, FastAPI, SQLAlchemy, PostgreSQL, Argon2, pytest |
| Containers | Docker (multi-layer cached build, non-root user) |
| Orchestration | Kubernetes (minikube, 2 nodes), Helm |
| Secrets | Sealed Secrets (kubeseal) |
| Planned | GitHub Actions, GHCR, Trivy, Argo CD, Prometheus, Grafana, Ingress + TLS, HPA, NetworkPolicies |

## Repository layout

| Path | Purpose |
|---|---|
| `auth-system/` | Application code, tests, `Dockerfile`, `.env.example` |
| `charts/auth-platform/` | Helm chart: app, PostgreSQL, Mailpit, ConfigMap, table-creation hook |
| `sealed-secrets/` | Encrypted `SealedSecret` manifests (safe to commit) |
| `docs/manual-deploy/` | The plain `kubectl` manifests used to learn the deployment before Helm |
| `argocd/` | Argo CD application definitions (planned) |
| `monitoring/` | Prometheus and Grafana configuration (planned) |
| `.github/workflows/` | CI pipeline (planned) |

## Prerequisites

Docker, minikube, kubectl, Helm 3 or newer, and the [kubeseal](https://github.com/bitnami/sealed-secrets) CLI.

## Run it locally

**1. Start the cluster**

```bash
minikube start -p gitops --driver=docker --cpus=4 --memory=3072 --nodes=2
minikube -p gitops addons enable ingress
minikube -p gitops addons enable metrics-server
```

Note that `--memory` and `--cpus` apply to each node.

**2. Build the image and load it into the cluster**

```bash
cd auth-system
docker build -t auth-system:dev .
minikube -p gitops image load auth-system:dev
cd ..
```

**3. Install the Sealed Secrets controller**

```bash
helm repo add sealed-secrets https://bitnami.github.io/sealed-secrets
helm repo update
helm install sealed-secrets sealed-secrets/sealed-secrets -n kube-system \
  --set-string fullnameOverride=sealed-secrets-controller
```

**4. Create your own sealed secrets**

The files in `sealed-secrets/` are encrypted for the original cluster's key, so a new cluster cannot open them. Seal your own with the same names and namespace:

```bash
kubectl create namespace auth
read -rs DBPASS; echo

kubectl create secret generic postgres-secret -n auth \
  --from-literal=POSTGRES_USER=myuser \
  --from-literal=POSTGRES_PASSWORD="$DBPASS" \
  --from-literal=POSTGRES_DB=auth_db \
  --dry-run=client -o yaml | kubeseal --format yaml > sealed-secrets/postgres-sealed.yaml

kubectl create secret generic auth-secret -n auth \
  --from-literal=DATABASE_URL="postgresql+psycopg2://myuser:${DBPASS}@postgres:5432/auth_db" \
  --from-literal=SECRET_KEY="$(openssl rand -hex 32)" \
  --dry-run=client -o yaml | kubeseal --format yaml > sealed-secrets/auth-sealed.yaml

unset DBPASS
kubectl apply -f sealed-secrets/
```

**5. Install the chart**

```bash
helm install auth charts/auth-platform -n auth --wait --timeout 3m
```

**6. Open the app** (run each in its own terminal)

```bash
kubectl port-forward -n auth svc/auth-app 8080:8000
kubectl port-forward -n auth svc/mailpit 8025:8025
```

Sign up at http://localhost:8080, then open http://localhost:8025 to read the verification email.

Useful Helm commands:

```bash
helm upgrade auth charts/auth-platform -n auth --set replicaCount=3 --wait
helm history auth -n auth
helm rollback auth 1 -n auth --wait
```

## Design decisions

| Decision | Reason |
|---|---|
| Secrets are created outside the chart (`existingSecret`) and stored in Git only as SealedSecrets | The chart never contains credentials, yet the full stack stays reproducible from Git |
| Fixed Service names (`postgres`, `mailpit`, `auth-app`) | The app's `DATABASE_URL` and SMTP settings depend on those hostnames |
| Table creation runs as a `post-install,post-upgrade` Helm hook | PostgreSQL is part of the same release, so a pre-install hook would run before the database exists |
| `postgres:17` with `PGDATA` in a subdirectory of the volume | PostgreSQL 18 changed its data directory layout, and a subdirectory avoids conflicts with `lost+found` |
| Non-root numeric user, `runAsNonRoot`, no privilege escalation | Limits the damage if the container is compromised |
| Resource requests and limits on the app | Required for metrics and autoscaling later |
| Explicit driver in the database URL (`postgresql+psycopg2://`) | The plain `postgresql://` form selects a different driver than the one installed in the image |

## Troubleshooting notes

- **`No module named 'psycopg'`**: the database URL must use `postgresql+psycopg2://`, matching the driver in `requirements.txt`.
- **`ImagePullBackOff` on the app**: the image only exists on the cluster nodes, so load it with `minikube image load` and keep `imagePullPolicy: IfNotPresent`.
- **Helm refuses to install (`cannot reuse a name`)**: the release already exists, so use `helm upgrade --install`.
- **Helm cannot find the chart**: the file names must be exactly `Chart.yaml` and `values.yaml`.

## Roadmap

- [x] Containerize the application (non-root, layer-cached Dockerfile)
- [x] Deploy by hand with plain manifests to understand each component
- [x] Package everything as a Helm chart, with upgrade and rollback
- [x] Secrets in Git with Sealed Secrets
- [ ] CI with GitHub Actions: lint, test, build, Trivy scan, push to GHCR
- [ ] GitOps delivery with Argo CD
- [ ] Observability: Prometheus, Grafana dashboards and alerts, `/metrics` endpoint
- [ ] Ingress with TLS, autoscaling with a load test, NetworkPolicies
- [ ] Architecture diagram and screenshots in `docs/`

## Known limitations and future improvements

- Verification and reset tokens travel in URLs and therefore appear in access logs. In production they should be masked in logs.
- Sealed secrets are tied to the cluster's private key, so deleting the cluster means re-sealing (back up the key outside the repo).
- PostgreSQL runs as a single replica without backups. A production setup would use an operator such as CloudNativePG.
- The image is loaded into minikube directly until CI publishes it to a registry.