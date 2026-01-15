import os
import json
import time
import uuid
import random
from datetime import datetime
from flask import Flask, request, jsonify
import pika
import redis

# ============================================================================
# Environment Configuration
# ============================================================================
RABBIT_HOST = os.getenv("RABBIT_HOST", "localhost")
RABBIT_USER = os.getenv("RABBIT_USER", "guest")
RABBIT_PASS = os.getenv("RABBIT_PASS", "guest")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = 6379

app = Flask(__name__)

# Load bot names from file
with open('bot_names.txt', 'r') as f:
    BOT_NAMES = [line.strip() for line in f if line.strip()]

# ============================================================================
# Helper Functions
# ============================================================================

def get_rabbit_connection():
    """Create and return a RabbitMQ connection."""
    creds = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
    params = pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=creds,
        heartbeat=30,
        blocked_connection_timeout=300
    )
    return pika.BlockingConnection(params)


def get_redis():
    """Get Redis connection."""
    return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def generate_fake_user_id():
    """Generate a fake bot user ID."""
    bot_name = random.choice(BOT_NAMES)
    return f"bot-{bot_name}-{uuid.uuid4().hex[:4]}"


def generate_session_id():
    """Generate a unique session ID."""
    return f"s-{uuid.uuid4().hex[:12]}"


def generate_user_id():
    """Generate a unique user ID."""
    return f"u-{uuid.uuid4().hex[:8]}"


# ============================================================================
# API Endpoints
# ============================================================================

@app.route("/", methods=["GET"])
def root():
    """Root endpoint / health check."""
    return jsonify({"ok": True, "msg": "Chat API running"})


@app.route("/api/connect", methods=["POST"])
def connect():
    """
    Start a new chat session.
    Creates a real user and assigns a fake bot partner.
    """
    try:
        r = get_redis()
        
        # Generate IDs
        user_id = generate_user_id()
        bot_id = generate_fake_user_id()
        session_id = generate_session_id()
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Create session data
        session_data = {
            "id": session_id,
            "user_a": user_id,
            "user_b": bot_id,
            "created_at": timestamp,
            "total_messages": 0
        }
        
        # Store session in Redis
        r.set(f"session:{session_id}", json.dumps(session_data))
        r.sadd("sessions", session_id)
        
        # Store user data
        user_data = {
            "id": user_id,
            "name": f"User-{user_id[-4:]}",
            "active": True,
            "session_id": session_id,
            "message_count": 0
        }
        r.set(f"user:{user_id}", json.dumps(user_data))
        r.sadd("users", user_id)
        
        # Store bot data
        bot_data = {
            "id": bot_id,
            "name": f"Bot-{bot_id[-4:]}",
            "active": True,
            "session_id": session_id,
            "message_count": 0
        }
        r.set(f"user:{bot_id}", json.dumps(bot_data))
        
        return jsonify(session_data), 200
        
    except Exception as e:
        app.logger.error(f"Error in /connect: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/next", methods=["POST"])
def next_chat():
    """
    Disconnect current session and start a new one.
    Keeps the same user but creates a new bot.
    """
    try:
        payload = request.get_json(force=True, silent=True) or {}
        current_session_id = payload.get("current_session_id")
        
        if not current_session_id:
            return jsonify({"error": "missing 'current_session_id'"}), 400
        
        r = get_redis()
        
        # Get old session data
        old_session_key = f"session:{current_session_id}"
        if not r.exists(old_session_key):
            return jsonify({"error": "session not found"}), 404
            
        old_session_data = json.loads(r.get(old_session_key))
        user_id = old_session_data.get("user_a")
        old_bot_id = old_session_data.get("user_b")
        
        # Delete old session
        r.delete(old_session_key)
        r.srem("sessions", current_session_id)
        
        # Delete old bot
        if old_bot_id:
            r.delete(f"user:{old_bot_id}")
        
        # Delete old chat history
        r.delete(f"chat:{current_session_id}")
        
        # Create new bot and session
        bot_id = generate_fake_user_id()
        session_id = generate_session_id()
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        session_data = {
            "id": session_id,
            "user_a": user_id,
            "user_b": bot_id,
            "created_at": timestamp,
            "total_messages": 0
        }
        
        r.set(f"session:{session_id}", json.dumps(session_data))
        r.sadd("sessions", session_id)
        
        # Update user with new session
        if r.exists(f"user:{user_id}"):
            user_data = json.loads(r.get(f"user:{user_id}"))
            user_data["session_id"] = session_id
            r.set(f"user:{user_id}", json.dumps(user_data))
        
        # Create new bot
        bot_data = {
            "id": bot_id,
            "name": f"Bot-{bot_id[-4:]}",
            "active": True,
            "session_id": session_id,
            "message_count": 0
        }
        r.set(f"user:{bot_id}", json.dumps(bot_data))
        
        return jsonify(session_data), 200
        
    except Exception as e:
        app.logger.error(f"Error in /next: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/message", methods=["POST"])
def send_message():
    """
    Accept a chat message and queue it to RabbitMQ.
    The worker will generate a bot response.
    """
    try:
        payload = request.get_json(force=True, silent=True) or {}
        
        session_id = payload.get("session_id")
        sender_id = payload.get("sender_id")
        text = payload.get("text")
        
        if not all([session_id, sender_id, text]):
            return jsonify({"error": "missing required fields: session_id, sender_id, text"}), 400
        
        # Create message object
        message_id = f"m-{uuid.uuid4().hex[:12]}"
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        message = {
            "id": message_id,
            "session_id": session_id,
            "sender_id": sender_id,
            "text": text,
            "timestamp": timestamp
        }
        
        # Publish to RabbitMQ
        conn = get_rabbit_connection()
        ch = conn.channel()
        ch.queue_declare(queue="chat_messages", durable=False)
        ch.basic_publish(
            exchange="",
            routing_key="chat_messages",
            body=json.dumps(message).encode()
        )
        conn.close()
        
        # Increment user messages sent counter
        r = get_redis()
        r.incr("user_messages_sent", amount=1)
        
        # Update session message count
        session_key = f"session:{session_id}"
        if r.exists(session_key):
            session_data = json.loads(r.get(session_key))
            session_data["total_messages"] = session_data.get("total_messages", 0) + 1
            r.set(session_key, json.dumps(session_data))
        
        # Update sender's message count
        user_key = f"user:{sender_id}"
        if r.exists(user_key):
            user_data = json.loads(r.get(user_key))
            user_data["message_count"] = user_data.get("message_count", 0) + 1
            r.set(user_key, json.dumps(user_data))
        
        return jsonify(message), 201
        
    except Exception as e:
        app.logger.error(f"Error in /message: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/chatlog", methods=["GET"])
def chatlog():
    """
    Get chat history for a session from Redis.
    """
    try:
        session_id = request.args.get("session_id")
        
        if not session_id:
            return jsonify({"error": "missing 'session_id' query parameter"}), 400
        
        r = get_redis()
        
        # Get messages from Redis list (most recent first)
        chat_key = f"chat:{session_id}"
        raw_messages = r.lrange(chat_key, 0, -1)
        
        # Parse messages
        messages = []
        for raw_msg in reversed(raw_messages):  # Reverse to get chronological order
            try:
                msg_data = json.loads(raw_msg)
                messages.append({
                    "id": f"m-{len(messages)}",
                    "sender_id": msg_data.get("sender", "unknown"),
                    "text": msg_data.get("text", ""),
                    "timestamp": datetime.fromtimestamp(msg_data.get("ts", time.time())).isoformat() + "Z",
                    "session_id": session_id
                })
            except:
                continue
        
        return jsonify({
            "session_id": session_id,
            "messages": messages
        }), 200
        
    except Exception as e:
        app.logger.error(f"Error in /chatlog: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get global statistics."""
    try:
        r = get_redis()
        
        # Count sessions
        total_sessions = r.scard("sessions")
        
        # Count active users
        user_ids = r.smembers("users")
        active_users = 0
        for user_id in user_ids:
            user_key = f"user:{user_id}"
            if r.exists(user_key):
                user_data = json.loads(r.get(user_key))
                if user_data.get("active", False):
                    active_users += 1
        
        # Get total processed from worker
        bot_messages_sent = int(r.get("bot_messages_sent") or 0)
        user_messages_sent = int(r.get("user_messages_sent") or 0)
        
        return jsonify({
            "current_active_sessions": total_sessions,
            "current_human_users": active_users,
            "user_messages_sent": user_messages_sent,
            "bot_messages_sent": bot_messages_sent
        }), 200
        
    except Exception as e:
        app.logger.error(f"Error in /stats: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/session/<session_id>", methods=["DELETE"])
def delete_session(session_id):
    """
    Delete a session and all associated data (users, bot, chat history).
    """
    try:
        r = get_redis()
        
        # Get session data
        session_key = f"session:{session_id}"
        if not r.exists(session_key):
            return jsonify({"error": "session not found"}), 404
        
        session_data = json.loads(r.get(session_key))
        user_a_id = session_data.get("user_a")
        user_b_id = session_data.get("user_b")
        
        # Delete session
        r.delete(session_key)
        r.srem("sessions", session_id)
        
        # Delete chat history
        r.delete(f"chat:{session_id}")
        
        # Delete both users (real user and bot)
        if user_a_id:
            r.delete(f"user:{user_a_id}")
            r.srem("users", user_a_id)
        
        if user_b_id:
            r.delete(f"user:{user_b_id}")
        
        return jsonify({
            "ok": True,
            "msg": "session and users deleted",
            "session_id": session_id
        }), 200
        
    except Exception as e:
        app.logger.error(f"Error in /session DELETE: {e}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# Main
# ============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("Starting Chat API")
    print(f"Redis: {REDIS_HOST}:{REDIS_PORT}")
    print(f"RabbitMQ: {RABBIT_HOST}")
    print("=" * 60)
    app.run(host='0.0.0.0', port=5000, debug=True)
