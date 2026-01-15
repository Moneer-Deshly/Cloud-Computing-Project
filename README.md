# Cloud-Native Chat Application - Project Report

## Overview
This project implements a cloud-native, chat application where users are randomly paired with AI bots. **Application URL:** http://129.192.83.182:30080

## Project Demo

### Initial Landing Page

The application starts with a simple landing page containing a single "Connect" button. Users don't need to register or log in—they can start chatting immediately.

![Landing Page](landing-page.png)

### Active Chat Session

After clicking "Connect," the user is paired with a randomly selected AI bot. Each bot has a name like "Alex" or "Sam" from a predefined list. The chat interface shows messages from both the user and the bot.

When a user sends a message a worker-node in the backend selects a response from a file containing 100 pre-written messages and sends it back. This creates varied conversations that feel somewhat natural.

The "Next" button lets users switch to a new bot partner. When clicked, the old session is deleted, a new bot is assigned, and the chat history resets—all without reloading the page.

![Chat Session](chat-session.png)

### Workload Generator - Initial Configuration

The workload generator is a GUI tool built with Python tkinter to test the system under load. It has three main configuration options:

**Number of Sessions (1-100):** How many chat sessions to create simultaneously. Each session acts like a separate user.

**Messages per Minute (1-1000):** How many messages to send across all sessions. Higher values increase CPU load on workers, which triggers autoscaling.

**Next Call Interval (0-300 seconds):** How often to switch bot partners in random sessions. Set to 0 to disable.

![Workload Generator Configuration](workload-config.png)

### Workload Generator - Active Load Testing

This screenshot shows the generator running with active load. The statistics panel displays:

- **Active Sessions:** Current number of concurrent sessions
- **Total Sessions Created:** All sessions created since the test started
- **Total Messages Sent:** Total messages sent to the API
- **Total Next Calls:** How many times sessions switched bot partners
- **Errors:** Should stay at 0 for successful tests

The activity log shows timestamped events: session creations, message sends, and bot partner switches. The generator runs in a background thread, sending messages continuously while handling Next calls separately.

![Workload Generator Running](workload-running.png)

## Architecture
The system comprises six microservices in the `webapp-mq` namespace:
- **Frontend** + **NGINX**: Done using React.
- **Backend API**: REST API for connections, sessions, and messages. Done using Flask.  
- **Worker (1-10 replicas)**: Asynchronous bot response generator.
- **RabbitMQ**: Message queue decoupling API from workers.
- **Redis**: What we used as storage for sessions, users, chat history, and statistics.

## Architecture figure

![Flow: External workload generator / User → Frontend/NGINX → Backend API → Redis + RabbitMQ → Worker (HPA-scaled) → Redis](architecture.png)

## Deployment
```bash
cd project && ./deploy-to-cluster.sh
```
Deploys all manifests from `k8s/`, restarts services, and waits for rollout completion. Verify with `kubectl get pods -n webapp-mq`.

## Testing & Validation

**Workload Generator** (`load_gen/workload_generator.py`): GUI tool to test autoscaling with different options, like sessions (1-100), message rate (1-1000/min), and bot-switching intervals.

**Resilience Testing** (`test-resilience.sh`): Automated script killing worker/app/frontend/nginx pods, validating Kubernetes self-healing and measuring recovery time (5-15 seconds).

**Autoscaling Results:** We set the parameters to 100 sessions and 1000 msg/min. CPU then hit 252%, which then scaled 1→5 workers in approximately 30s. After load distribution, CPU dropped to 46%, which then scaled down to 4 workers. We have the HPA targets set as: 70% CPU, 80% memory, 1-10 replicas.

**Resilience Results:** During the node failure test (pausing worker‑vm‑1), Kubernetes automatically rescheduled the pods to healthy nodes within 5 minutes, and throughout the entire process the API was fully available, getting response code HTTP 200 throughout.

## 12-Factor App Compliance

**I. Codebase:** Single Git repo with multiple deployments.  
**II. Dependencies:** Explicitly declared (`requirements.txt`, `package.json`), which are then isolated in containers.  
**III. Config:** Environment variables for RabbitMQ/Redis URLs, credentials in K8s Secrets.  
**IV. Backing Services:** Redis/RabbitMQ as attached resources via URLs.  
**V. Build, Release, Run:** GitLab CI builds images → tagged releases → K8s runs containers.  
**VI. Processes:** Stateless API/Workers, all state in Redis, horizontally scalable.  
**VII. Port Binding:** Self-contained services (Flask on 5000, NGINX on 80).  
**VIII. Concurrency:** Workers scale horizontally via HPA, queue-based load distribution (results of testing mentioned above).  
**IX. Disposability:** Fast startup (approximately 5s), graceful shutdown (SIGTERM), HPA responsive.  
**X. Dev/Prod Parity:** Same Docker images and K8s manifests across environments.  
**XI. Logs:** All services write to stdout/stderr, collected via `kubectl logs`.  
**XII. Admin Processes:** One-off tasks via scripts (`test-resilience.sh`) or `kubectl run` jobs.  

## Design Decisions

**Message Queue (RabbitMQ):** Enables async processing, independent worker scaling, and resilience (messages persist during failures).

**Redis for State:** Centralized storage that allows stateless processes (12-Factor VI) and horizontal scaling.

**HPA with Dual Metrics:** CPU (70%) + Memory (80%) triggers provide reasonable autoscaling. The autoscaling was in fact so good that we had to make the workers include CPU-intensive work using SHA256 hashing to demonstrate realistic loads, as just high values as parameters to test autoscaling were not enough sometimes.

**NGINX Reverse Proxy:** Single entry point routing `/api/*` to backend, `/` to frontend. Enables future SSL termination and load balancing.

**Container-Based:** Ensures that the code "works everywhere", version-controlled environments, easy rollbacks, and efficient resource use.

## Why This Project Should Pass

**Microservices:** 6 independent services (Frontend, NGINX, API, Worker, RabbitMQ, Redis) with REST API and async message queue.  
**Cloud-Native:** Follows all 12-Factor principles—stateless processes, external config, backing services, disposability.  
**Autoscaling:** HPA scales workers 1→5 based on CPU (252%), then down to 4 (46%). Tested with workload generator.  
**Resilience:** Node failure (worker-vm-1 paused) resulted in zero downtime, automatic pod rescheduling. Automated test script validates recovery.  
**Infrastructure-as-Code:** All K8s manifests version-controlled, GitLab CI/CD pipeline, reproducible deployments.  
**Documentation:** Complete deployment guide, 12-Factor compliance explanation, design justifications.  

---

**Repository:** `project/` contains `app/` (Flask API + Worker), `chat-frontend/` (React), `k8s/` (manifests), `load_gen/` (workload generator), deployment/testing scripts.

**Author:** Group 67 | **Course:** FRTN90 Cloud-Computing | **Date:** December 2025
