#!/usr/bin/env python3
"""
Worker to process chat messages and generate bot responses
"""
import os
import json
import time
import sys
import random
import pika
import redis

RABBIT_HOST = os.getenv("RABBIT_HOST", "localhost")
RABBIT_USER = os.getenv("RABBIT_USER", "guest")
RABBIT_PASS = os.getenv("RABBIT_PASS", "guest")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")

r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)

creds = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
params = pika.ConnectionParameters(host=RABBIT_HOST, credentials=creds, heartbeat=30)

# Load bot responses from file
with open('bot_responses.txt', 'r') as f:
    BOT_RESPONSES = [line.strip() for line in f if line.strip()]

print("=" * 60)
print("Starting Chat Worker")
print(f"Redis: {REDIS_HOST}:6379")
print(f"RabbitMQ: {RABBIT_HOST}")
print(f"Loaded {len(BOT_RESPONSES)} bot responses")
print("=" * 60)

while True:
    try:
        conn = pika.BlockingConnection(params)
        ch = conn.channel()
        ch.queue_declare(queue="chat_messages", durable=False)

        def on_msg(ch, method, properties, body):
            try:
                msg = json.loads(body.decode())
                session_id = msg.get("session_id", "unknown")
                sender_id = msg.get("sender_id", "u-demo")
                text = msg.get("text", "")
                
                print(f"\n[{session_id}] Processing message from {sender_id}: '{text}'")
                
                # Simulate some CPU work to demonstrate autoscaling
                import hashlib
                for _ in range(10000):
                    hashlib.sha256(text.encode()).hexdigest()
                
                # Get bot ID from session
                bot_id = "bot"
                session_data_raw = r.get(f"session:{session_id}")
                if session_data_raw:
                    session_data = json.loads(session_data_raw)
                    # Determine which user is the bot (not the sender)
                    user_a = session_data.get("user_a")
                    user_b = session_data.get("user_b")
                    bot_id = user_b if sender_id == user_a else user_a
                
                # Store user message
                r.lpush(f"chat:{session_id}", json.dumps({
                    "sender": sender_id,
                    "text": text,
                    "ts": time.time()
                }))
                print(f"  ✓ Stored user message")
                
                # Generate and store fake reply
                reply = random.choice(BOT_RESPONSES)
                r.lpush(f"chat:{session_id}", json.dumps({
                    "sender": bot_id,
                    "text": reply,
                    "ts": time.time()
                }))
                print(f"  ✓ Bot {bot_id} replied: '{reply}'")
                
                # Increment counters
                r.incr("total_processed", amount=1)
                r.incr("bot_messages_sent", amount=1)
                print(f"  ✓ Total user messages processed: {r.get('total_processed')}")
                print(f"  ✓ Total bot messages sent: {r.get('bot_messages_sent')}")
                
            except Exception as e:
                print(f"ERR processing: {e}", file=sys.stderr, flush=True)

        ch.basic_consume(queue="chat_messages", on_message_callback=on_msg, auto_ack=True)
        print("\n✓ Worker ready and consuming messages from RabbitMQ...")
        print("  (Press CTRL+C to quit)\n")
        ch.start_consuming()
        
    except KeyboardInterrupt:
        print("\n\nShutting down worker...")
        sys.exit(0)
    except Exception as e:
        print(f"Worker connection error: {e}. Retrying in 2s", file=sys.stderr, flush=True)
        time.sleep(2)
