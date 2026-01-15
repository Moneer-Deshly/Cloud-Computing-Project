#!/usr/bin/env python3
"""
Workload Generator for Chat Application
Generates load by creating sessions and sending messages
"""
import requests
import time
import random
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext

API_BASE = "http://129.192.83.182:30080/api"

class Session:
    def __init__(self, session_id, user_id):
        self.session_id = session_id
        self.user_id = user_id
        self.message_count = 0
        self.created_at = time.time()

class WorkloadGenerator:
    def __init__(self):
        self.sessions = []
        self.running = False
        self.stats = {
            "total_sessions_created": 0,
            "total_messages_sent": 0,
            "total_next_calls": 0,
            "errors": 0
        }
        self.lock = threading.Lock()
        
    def create_session(self):
        """Create a new chat session"""
        try:
            response = requests.post(f"{API_BASE}/connect", timeout=5)
            if response.status_code == 200:
                data = response.json()
                session = Session(data['id'], data['user_a'])
                with self.lock:
                    self.sessions.append(session)
                    self.stats["total_sessions_created"] += 1
                return session
            else:
                with self.lock:
                    self.stats["errors"] += 1
                return None
        except Exception as e:
            with self.lock:
                self.stats["errors"] += 1
            return None
    
    def send_message(self, session):
        """Send a message in a session"""
        messages = [
            "Hello!", "How are you?", "What's up?", "Nice to meet you!",
            "Tell me about yourself", "Where are you from?", "What do you do?",
            "This is interesting", "I agree", "That's cool", "Really?",
            "Awesome!", "LOL", "Haha", "Nice", "Great!", "Interesting",
            "Tell me more", "What else?", "I see", "Got it"
        ]
        
        try:
            text = random.choice(messages)
            response = requests.post(
                f"{API_BASE}/message",
                json={
                    "session_id": session.session_id,
                    "sender_id": session.user_id,
                    "text": text
                },
                timeout=5
            )
            if response.status_code == 201:
                with self.lock:
                    session.message_count += 1
                    self.stats["total_messages_sent"] += 1
                return True
            else:
                with self.lock:
                    self.stats["errors"] += 1
                return False
        except Exception as e:
            with self.lock:
                self.stats["errors"] += 1
            return False
    
    def call_next(self, session):
        """Call next to get a new chat partner"""
        try:
            response = requests.post(
                f"{API_BASE}/next",
                json={"current_session_id": session.session_id},
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                # Update session with new ID
                session.session_id = data['id']
                session.message_count = 0
                with self.lock:
                    self.stats["total_next_calls"] += 1
                return True
            else:
                with self.lock:
                    self.stats["errors"] += 1
                return False
        except Exception as e:
            with self.lock:
                self.stats["errors"] += 1
            return False
    
    def delete_session(self, session):
        """Delete a session"""
        try:
            response = requests.delete(
                f"{API_BASE}/session/{session.session_id}",
                timeout=5
            )
            return response.status_code == 200
        except:
            return False
    
    def worker_thread(self, num_sessions, messages_per_min, next_interval_sec, log_callback):
        """Worker thread that generates load"""
        log_callback(f"Starting workload generator...")
        log_callback(f"Creating {num_sessions} sessions...")
        
        # Create initial sessions
        for i in range(num_sessions):
            session = self.create_session()
            if session:
                log_callback(f"Created session {i+1}/{num_sessions}: {session.session_id}")
            else:
                log_callback(f"Failed to create session {i+1}/{num_sessions}")
            time.sleep(0.1)  # Small delay to avoid overwhelming the server
        
        log_callback(f"\nStarted load generation:")
        log_callback(f"  - Messages per minute: {messages_per_min}")
        log_callback(f"  - Next call interval: {next_interval_sec}s")
        log_callback(f"  - Active sessions: {len(self.sessions)}\n")
        
        message_delay = 60.0 / messages_per_min if messages_per_min > 0 else 1.0
        next_call_time = time.time() + next_interval_sec
        
        while self.running and len(self.sessions) > 0:
            # Send a random message from a random session
            if messages_per_min > 0:
                with self.lock:
                    if self.sessions:
                        session = random.choice(self.sessions)
                
                if self.send_message(session):
                    log_callback(f"[{datetime.now().strftime('%H:%M:%S')}] Sent message in session {session.session_id[:8]}... (count: {session.message_count})")
                
                time.sleep(message_delay)
            
            # Check if it's time to call next on a random session
            if next_interval_sec > 0 and time.time() >= next_call_time:
                with self.lock:
                    if self.sessions:
                        session = random.choice(self.sessions)
                
                log_callback(f"\n[{datetime.now().strftime('%H:%M:%S')}] Calling NEXT for session {session.session_id[:8]}...")
                if self.call_next(session):
                    log_callback(f"[{datetime.now().strftime('%H:%M:%S')}] Got new session: {session.session_id[:8]}...\n")
                
                next_call_time = time.time() + next_interval_sec
        
        log_callback("\nStopping workload generator...")
        log_callback("Cleaning up sessions...")
        
        # Clean up all sessions
        with self.lock:
            for session in self.sessions:
                self.delete_session(session)
            self.sessions.clear()
        
        log_callback("Workload generator stopped.")

class WorkloadGeneratorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Chat Workload Generator")
        self.root.geometry("700x600")
        
        self.generator = WorkloadGenerator()
        self.worker = None
        
        self.setup_ui()
    
    def setup_ui(self):
        # Configuration Frame
        config_frame = ttk.LabelFrame(self.root, text="Configuration", padding=10)
        config_frame.pack(fill="x", padx=10, pady=5)
        
        # Number of sessions
        ttk.Label(config_frame, text="Number of Sessions:").grid(row=0, column=0, sticky="w", pady=5)
        self.sessions_var = tk.IntVar(value=5)
        ttk.Spinbox(config_frame, from_=1, to=100, textvariable=self.sessions_var, width=10).grid(row=0, column=1, sticky="w", padx=5)
        
        # Messages per minute
        ttk.Label(config_frame, text="Messages per Minute:").grid(row=1, column=0, sticky="w", pady=5)
        self.messages_var = tk.IntVar(value=30)
        ttk.Spinbox(config_frame, from_=1, to=1000, textvariable=self.messages_var, width=10).grid(row=1, column=1, sticky="w", padx=5)
        
        # Next call interval
        ttk.Label(config_frame, text="Next Call Interval (seconds):").grid(row=2, column=0, sticky="w", pady=5)
        self.next_interval_var = tk.IntVar(value=30)
        ttk.Spinbox(config_frame, from_=0, to=300, textvariable=self.next_interval_var, width=10).grid(row=2, column=1, sticky="w", padx=5)
        ttk.Label(config_frame, text="(0 = disabled)").grid(row=2, column=2, sticky="w")
        
        # Control Buttons
        control_frame = ttk.Frame(self.root)
        control_frame.pack(fill="x", padx=10, pady=5)
        
        self.start_button = ttk.Button(control_frame, text="Start Load Generation", command=self.start_load)
        self.start_button.pack(side="left", padx=5)
        
        self.stop_button = ttk.Button(control_frame, text="Stop", command=self.stop_load, state="disabled")
        self.stop_button.pack(side="left", padx=5)
        
        self.stats_button = ttk.Button(control_frame, text="Refresh Stats", command=self.refresh_stats)
        self.stats_button.pack(side="left", padx=5)
        
        # Stats Frame
        stats_frame = ttk.LabelFrame(self.root, text="Statistics", padding=10)
        stats_frame.pack(fill="x", padx=10, pady=5)
        
        self.stats_text = tk.Text(stats_frame, height=6, width=60, state="disabled")
        self.stats_text.pack()
        
        # Log Frame
        log_frame = ttk.LabelFrame(self.root, text="Activity Log", padding=10)
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=80)
        self.log_text.pack(fill="both", expand=True)
        
        self.refresh_stats()
    
    def log(self, message):
        """Add message to log"""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.root.update()
    
    def start_load(self):
        """Start load generation"""
        if self.generator.running:
            return
        
        num_sessions = self.sessions_var.get()
        messages_per_min = self.messages_var.get()
        next_interval = self.next_interval_var.get()
        
        self.generator.running = True
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        
        self.log_text.delete(1.0, tk.END)
        
        self.worker = threading.Thread(
            target=self.generator.worker_thread,
            args=(num_sessions, messages_per_min, next_interval, self.log),
            daemon=True
        )
        self.worker.start()
        
        # Start stats refresh timer
        self.refresh_stats_loop()
    
    def stop_load(self):
        """Stop load generation"""
        self.generator.running = False
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
    
    def refresh_stats(self):
        """Refresh statistics display"""
        stats = self.generator.stats
        active_sessions = len(self.generator.sessions)
        
        stats_text = f"""
Active Sessions: {active_sessions}
Total Sessions Created: {stats['total_sessions_created']}
Total Messages Sent: {stats['total_messages_sent']}
Total Next Calls: {stats['total_next_calls']}
Errors: {stats['errors']}
        """
        
        self.stats_text.config(state="normal")
        self.stats_text.delete(1.0, tk.END)
        self.stats_text.insert(1.0, stats_text.strip())
        self.stats_text.config(state="disabled")
    
    def refresh_stats_loop(self):
        """Periodically refresh stats while running"""
        if self.generator.running:
            self.refresh_stats()
            self.root.after(2000, self.refresh_stats_loop)

def main():
    root = tk.Tk()
    app = WorkloadGeneratorGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
