#!/bin/bash
# Resilience Testing Script
# Tests pod resilience by killing pods and verifying recovery

set -e

NAMESPACE="webapp-mq"
API_URL="http://129.192.83.182:30080/api/stats"

echo "=========================================="
echo "Resilience Testing Script"
echo "=========================================="
echo ""

# Function to check if API is responding
check_api() {
    local response=$(curl -s -o /dev/null -w "%{http_code}" "$API_URL" 2>/dev/null || echo "000")
    if [ "$response" = "200" ]; then
        echo "✓ API is responding (HTTP $response)"
        return 0
    else
        echo "✗ API is NOT responding (HTTP $response)"
        return 1
    fi
}

# Function to kill pods
kill_pods() {
    local pod_type=$1
    local count=$2
    
    echo ""
    echo "----------------------------------------"
    echo "Test: Killing $count $pod_type pod(s)"
    echo "----------------------------------------"
    
    # Get pod names
    local pods=($(kubectl get pods -n $NAMESPACE -l app=$pod_type -o jsonpath='{.items[*].metadata.name}' | tr ' ' '\n' | head -n $count))
    
    if [ ${#pods[@]} -eq 0 ]; then
        echo "✗ No $pod_type pods found!"
        return 1
    fi
    
    echo "Target pods: ${pods[@]}"
    echo ""
    
    # Check API before
    echo "Before deletion:"
    check_api
    local before_status=$?
    
    # Kill pods
    echo ""
    echo "Deleting pod(s)..."
    for pod in "${pods[@]}"; do
        kubectl delete pod -n $NAMESPACE $pod --grace-period=0 --force &
    done
    wait
    
    echo "✓ Pod(s) deleted"
    echo ""
    
    # Monitor recovery
    echo "Monitoring recovery (checking every 2 seconds)..."
    local max_attempts=30
    local attempt=0
    local recovered=false
    
    while [ $attempt -lt $max_attempts ]; do
        sleep 2
        attempt=$((attempt + 1))
        
        if check_api; then
            recovered=true
            break
        fi
    done
    
    echo ""
    if [ "$recovered" = true ]; then
        echo "✓ System recovered! API responding after ${attempt} checks (~$((attempt * 2))s)"
    else
        echo "✗ System did NOT recover within $((max_attempts * 2)) seconds"
        return 1
    fi
    
    # Show new pod status
    echo ""
    echo "New pod status:"
    kubectl get pods -n $NAMESPACE -l app=$pod_type
    
    echo ""
    echo "Recovery time: ~$((attempt * 2)) seconds"
    echo "✓ Test PASSED"
    
    return 0
}

# Main test sequence
echo "Starting resilience tests..."
echo ""

# Test 1: Kill one worker pod
kill_pods "worker" 1

# Wait between tests
echo ""
echo "Waiting 10 seconds before next test..."
sleep 10

# Test 2: Kill multiple worker pods
kill_pods "worker" 2

# Wait between tests
echo ""
echo "Waiting 10 seconds before next test..."
sleep 10

# Test 3: Kill app pod
kill_pods "app" 1

# Wait between tests
echo ""
echo "Waiting 10 seconds before next test..."
sleep 10

# Test 4: Kill frontend pod
kill_pods "frontend" 1

# Wait between tests
echo ""
echo "Waiting 10 seconds before next test..."
sleep 10

# Test 5: Kill nginx pod (most critical)
kill_pods "nginx" 1

# Final summary
echo ""
echo "=========================================="
echo "All Resilience Tests Completed!"
echo "=========================================="
echo ""
echo "Summary:"
kubectl get pods -n $NAMESPACE
echo ""
echo "Final API check:"
check_api

echo ""
echo "✓ Resilience testing complete!"
