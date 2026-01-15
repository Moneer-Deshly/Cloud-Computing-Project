#!/bin/bash
set -e

# Delete the entire namespace (removes all resources)
echo "Deleting namespace webapp-mq..."
kubectl delete namespace webapp-mq --ignore-not-found=true
echo "Done"
