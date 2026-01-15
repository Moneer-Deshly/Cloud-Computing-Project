from datetime import datetime
from flask import request

# In-memory dummy storage
users = [
    {"id": "u-0001", "name": "Alice", "active": True, "session_id": "s-2025", "message_count": 5},
    {"id": "u-FAKE2", "name": "Bob", "active": True, "session_id": "s-2025", "message_count": 3},
]

sessions = [
    {"id": "s-2025", "user_a": "u-0001", "user_b": "u-FAKE2", "created_at": "2025-12-05T14:00:00Z", "total_messages": 9}
]

messages = [
    {"id": "m-1234", "text": "Hello!", "sender_id": "u-0001", "session_id": "s-2025", "timestamp": "2025-12-06T15:00:00Z"}
]

# Users
def get_users():
    return users

def get_user(id):
    for u in users:
        if u["id"] == id:
            return u
    return {"error": "User not found"}, 404

def delete_user(id):
    global users
    users = [u for u in users if u["id"] != id]
    return "", 204

# Chat sessions
def connect():
    new_session = {
        "id": f"s-{len(sessions)+2025}",
        "user_a": "u-0001",
        "user_b": "u-FAKE2",
        "created_at": datetime.utcnow().isoformat() + "Z",
        "total_messages": 0
    }
    sessions.append(new_session)
    return new_session

def next_chat(body):
    current_id = body.get("current_session_id")
    # just a dummy: remove current and create new
    global sessions
    sessions = [s for s in sessions if s["id"] != current_id]
    return connect()

def send_message(body):
    msg = {
        "id": f"m-{len(messages)+1234}",
        "text": body["text"],
        "sender_id": body["sender_id"],
        "session_id": body["session_id"],
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    messages.append(msg)
    return msg, 201

def chatlog(session_id):
    session_messages = [m for m in messages if m["session_id"] == session_id]
    return {"session_id": session_id, "messages": session_messages}

# Sessions
def get_sessions():
    return sessions

def get_session(id):
    for s in sessions:
        if s["id"] == id:
            return s
    return {"error": "Session not found"}, 404

def delete_session(id):
    global sessions
    sessions = [s for s in sessions if s["id"] != id]
    return "", 204

# Stats
def get_stats():
    return {
        "total_sessions": len(sessions),
        "total_messages": len(messages),
        "active_users": len([u for u in users if u["active"]])
    }

# Root
def root():
    return {"ok": True, "msg": "Chat API running"}

# Don't know where to put this
def cors_preflight():
    # generic OPTIONS handler
    return "", 200, {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
    }
