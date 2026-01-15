# Workload Generator

A GUI-based load testing tool for the chat application.

## Features

- Create multiple concurrent chat sessions
- Control message sending rate (messages per minute)
- Randomly call `/next` endpoint at configurable intervals
- Real-time statistics and activity logging
- Automatic session cleanup on stop

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python workload_generator.py
```

## Configuration Options

- **Number of Sessions**: How many chat sessions to create (1-100)
- **Messages per Minute**: Rate of message sending across all sessions (1-1000)
- **Next Call Interval**: How often (in seconds) to randomly call `/next` on a session (0 = disabled)

## What It Tests

- `/api/connect` - Session creation
- `/api/message` - Message sending via RabbitMQ
- `/api/next` - Session switching
- `/api/session/<id>` (DELETE) - Session cleanup
- Worker processing via RabbitMQ
- Redis storage and retrieval
