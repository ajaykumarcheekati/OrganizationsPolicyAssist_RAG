import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { hrApi } from "../api/hrApi";

export default function ChatAssistant() {
  const { session, handleApiError } = useAuth();
  const conversationStorageKey = `hr-chat:${session.employeeId}`;

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [conversationId, setConversationId] = useState(() => {
    const savedConversationId = localStorage.getItem(conversationStorageKey);

    if (savedConversationId) return savedConversationId;

    const newConversationId = crypto.randomUUID();
    localStorage.setItem(conversationStorageKey, newConversationId);
    return newConversationId;
  });

  async function sendMessage(e) {
    e.preventDefault();

    const text = question.trim();
    if (!text || loading) return;

    const assistantId = crypto.randomUUID();
    setMessages((prev) => [
      ...prev,
      { role: "user", content: text },
      {
        id: assistantId,
        role: "assistant",
        content: "",
        status: "Analyzing your request...",
      },
    ]);

    setQuestion("");
    setLoading(true);

    try {
      await hrApi.chatStream(text, conversationId, session.token, (event) => {
        if (event.type === "status") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, status: event.content } : m,
            ),
          );
        } else if (event.type === "token") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: m.content + event.content, status: null }
                : m,
            ),
          );
        } else if (event.type === "done") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, status: null } : m,
            ),
          );
        }
      });
    } catch (error) {
      if (!handleApiError(error)) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: `Error: ${error.message}`, status: null }
              : m,
          ),
        );
      }
    } finally {
      setLoading(false);
    }
  }

  function startNewConversation() {
    if (loading) return;

    const newConversationId = crypto.randomUUID();
    localStorage.setItem(conversationStorageKey, newConversationId);
    setConversationId(newConversationId);
    setMessages([]);
  }

  return (
    <>
      <div className="chat-actions">
        <button type="button" onClick={startNewConversation} disabled={loading}>
          New conversation
        </button>
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="welcome">
            Ask about HR policies, your PTO balance, or plan your upcoming
            leave.
          </div>
        )}

        {messages.map((msg, index) => (
          <div key={msg.id || index} className={`message ${msg.role}`}>
            <strong>{msg.role === "user" ? "You" : "HR Assistant"}</strong>
            <div style={{ whiteSpace: "pre-wrap" }}>
              {msg.content || msg.status || ""}
            </div>
          </div>
        ))}
      </div>

      <form onSubmit={sendMessage} className="chat-input">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask your HR question..."
          disabled={loading}
        />

        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? "Please wait" : "Send"}
        </button>
      </form>
    </>
  );
}
