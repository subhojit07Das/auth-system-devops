# minikube-gitops-platform

A GitOps-driven Kubernetes platform running a FastAPI + PostgreSQL
authentication service on minikube, with CI/CD and monitoring.

## Stack
FastAPI, PostgreSQL, Docker, Kubernetes (minikube), Helm,
GitHub Actions, Argo CD, Prometheus, Grafana

## Repository layout
| Folder | Purpose |
|---|---|
| `auth-system/` | Application code, tests and Dockerfile |
| `charts/` | Helm chart |
| `argocd/` | Argo CD application definitions |
| `monitoring/` | Prometheus/Grafana configuration and dashboards |
| `docs/` | Architecture diagram and notes |
| `.github/workflows/` | CI pipeline |

## Status
Work in progress.
