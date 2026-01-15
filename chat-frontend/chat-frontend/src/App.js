import React, { useState, useEffect } from "react";
import { API_BASE } from "./config";

function App() {
  const [sessionId, setSessionId] = useState(null);
  const [userId, setUserId] = useState(null);
  const [chat, setChat] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [connected, setConnected] = useState(false);

  const connect = async () => {
    const res = await fetch(`${API_BASE}/connect`, { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      setSessionId(data.id);
      setUserId(data.user_a);
      setChat([]);
      setConnected(true);
    }
  };

  const nextChat = async () => {
    if (!sessionId) return connect();
    const res = await fetch(`${API_BASE}/next`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_session_id: sessionId }),
    });
    if (res.ok) {
      const data = await res.json();
      setSessionId(data.id);
      setUserId(data.user_a);
      setChat([]);
    }
  };

 const sendMessage = async (event) => {
  event.preventDefault()
  if (!input.trim()) return;
  const msgText = input.trim();

  // makes it update locally to update chat instantly
  setChat(prev => [
    ...prev,
    { sender_id: userId, text: msgText, ts: Date.now() }
  ]);
  setInput("");
  setLoading(true);

  await fetch(`${API_BASE}/message`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      sender_id: userId,
      text: msgText,
    }),
  });

  setLoading(false);
};

  useEffect(() => {
  if (!sessionId) return;

  const refreshChat = async () => {
    const res = await fetch(`${API_BASE}/chatlog?session_id=${sessionId}`);
    if (res.ok) {
      const data = await res.json();
      if (data && data.messages) {
        setChat(data.messages);
      }
    }
  };

  // poll every 2 s
  const interval = setInterval(refreshChat, 2000);
  return () => clearInterval(interval);
}, [sessionId]);

  useEffect(() => {
    const div = document.getElementById("chatBox");
    if (div) div.scrollTop = div.scrollHeight;
  }, [chat]);

  useEffect(() => {
    const handleBeforeUnload = () => {
      if (sessionId) {
        // Use sendBeacon for reliable cleanup on page unload
        navigator.sendBeacon(`${API_BASE}/session/${sessionId}`, JSON.stringify({ _method: 'DELETE' }));
        // Fallback fetch with keepalive
        fetch(`${API_BASE}/session/${sessionId}`, {
          method: 'DELETE',
          keepalive: true
        }).catch(() => {});
      }
    };

    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [sessionId]);

  return (
    <div style={styles.container}>
      <h2 style={styles.title}>Chat With Strangers - ChatApp</h2>

      {!connected ? (
        <button style={styles.connectBtn} onClick={connect}>Connect</button>
      ) : (
        <>
          <div style={styles.chatBox} id="chatBox">
            {chat.map((m, i) => {
              const isUser = m.sender_id === userId;              
              let displayName;
              
              if (isUser) {
                displayName = "You";
              } else if (m.sender_id.startsWith("bot-")) {
                // Extract name from "bot-Alex-a3f2" format
                const parts = m.sender_id.split("-");
                displayName = parts.length >= 2 ? parts[1] : "Stranger";
              } else {
                displayName = "Stranger";
              }
              
              return (
                <div
                  key={i}
                  style={isUser ? styles.userMsg : styles.botMsg}
                >
                  <b>{displayName}:</b> {m.text}
                </div>
              );
            })}
          </div>
          <form onSubmit={(e) => sendMessage(e)}>
            <div style={styles.controls}>
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Type message"
                style={styles.input}
              />
              <button disabled={loading}>Send</button>
            </div>
          </form>

          <div style={styles.navBtns}>
            <button onClick={nextChat}>Next</button>
          </div>
        </>
      )}
    </div>
  );
}

const styles = {
  container: { maxWidth: 600, margin: "40px auto", fontFamily: "Arial" },
  title: { textAlign: "center", marginBottom: "10px" },
  chatBox: {
    border: "1px solid #ccc",
    marginBottom: "10px",
    padding: "10px",
    height: "300px",
    overflowY: "auto",
  },
  userMsg: {
    textAlign: "right",
    background: "#d1f0ff",
    padding: "6px 8px",
    margin: "4px",
    borderRadius: "8px",
  },
  botMsg: {
    textAlign: "left",
    background: "#eee",
    padding: "6px 8px",
    margin: "4px",
    borderRadius: "8px",
  },
  controls: { display: "flex", gap: "5px" },
  input: { flex: 1, padding: "5px" },
  connectBtn: { display: "block", margin: "50px auto", padding: "10px 20px" },
  navBtns: { marginTop: "10px", textAlign: "center" },
};

export default App;