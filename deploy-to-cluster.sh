#!/bin/bash
set -e

K8S_DIR="$(dirname "$0")/k8s"

echo "Deploying to cluster..."

# Create namespace
kubectl apply -f "$K8S_DIR/00-namespace.yaml"

# Create secrets
kubectl apply -f "$K8S_DIR/05-secrets.yaml"

# Deploy backend services
kubectl apply -f "$K8S_DIR/10-redis.yaml"
kubectl apply -f "$K8S_DIR/20-rabbitmq.yaml"

# Deploy application
kubectl apply -f "$K8S_DIR/31-app-deployment.yaml"
kubectl apply -f "$K8S_DIR/41-worker-deployment.yaml"
kubectl apply -f "$K8S_DIR/42-worker-hpa.yaml"

# Deploy frontend
kubectl apply -f "$K8S_DIR/50-nginx-configmap.yaml"
kubectl apply -f "$K8S_DIR/51-nginx-deployment.yaml"
kubectl apply -f "$K8S_DIR/52-frontend-deployment.yaml"

# Force restart deployments to pull latest images
echo ""
echo "Restarting deployments to pull latest images..."
kubectl rollout restart deployment/app -n webapp-mq
kubectl rollout restart deployment/worker -n webapp-mq
kubectl rollout restart deployment/frontend -n webapp-mq

echo "Waiting for rollout to complete..."
kubectl rollout status deployment/app -n webapp-mq
kubectl rollout status deployment/worker -n webapp-mq
kubectl rollout status deployment/frontend -n webapp-mq

echo ""
echo "Deployment complete"
kubectl get pods -n webapp-mq
kubectl get svc -n webapp-mq
