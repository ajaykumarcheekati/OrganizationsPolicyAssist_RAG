import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { hrApi } from "../api/hrApi";
import ReactMarkdown from "react-markdown";

const QUICK_PROMPTS = [
  "What is my PTO balance for 2026?",
  "What is the notice period for requesting PTO?",
  "Show me my pending leave requests",
  "What are the rules for sick leave?",
];

export default function ChatAssistant() {
  const { session, handleApiError } = useAuth();
  const conversationStorageKey = `hr-chat:${session.employeeId}`;

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const [conversationId, setConversationId] = useState(() => {
    const saved = localStorage.getItem(conversationStorageKey);
    if (saved) return saved;
    const created = crypto.randomUUID();
    localStorage.setItem(conversationStorageKey, created);
    return created;
  });

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function submitPrompt(rawText) {
    const text = rawText.trim();
    if (!text || loading) return;

    const assistantId = crypto.randomUUID();
    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", content: text },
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
        } else if (event.type === "error") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: `Error: ${event.content}`, status: null }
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

  function sendMessage(e) {
    e.preventDefault();
    submitPrompt(question);
  }

  function startNewConversation() {
    if (loading) return;
    const newConversationId = crypto.randomUUID();
    localStorage.setItem(conversationStorageKey, newConversationId);
    setConversationId(newConversationId);
    setMessages([]);
  }

  return (
    <div className="chat-shell">
      <div className="chat-toolbar">
        <div className="chat-toolbar-info">
          <span className="status-dot" />
          <span>HR Policy & Leave Assistant</span>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={startNewConversation}
          disabled={loading}
        >
          + New conversation
        </button>
      </div>

      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="welcome-card">
            <div className="welcome-icon">HR</div>
            <h2>How can I help you today?</h2>
            <p>
              Ask about company leave policies, check your 2026 balances, or
              apply for and track time off.
            </p>
            <div className="prompt-chips">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="prompt-chip"
                  onClick={() => submitPrompt(prompt)}
                  disabled={loading}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`message-row ${msg.role}`}>
              <div className={`avatar ${msg.role}`}>
                {msg.role === "user" ? session.employeeId.slice(0, 2) : "AI"}
              </div>
              <div className={`message-bubble ${msg.role}`}>
                <div className="message-sender">
                  {msg.role === "user" ? "You" : "HR Assistant"}
                </div>
                {msg.content ? (
                  <div className="message-text">
                    {msg.role === "assistant" ? (
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    ) : (
                      msg.content
                    )}
                  </div>
                ) : (
                  <div className="message-status">
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span>{msg.status || "Thinking..."}</span>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      <form
        onSubmit={submitMessageSafe(sendMessage)}
        className="chat-input-bar"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about HR policies, PTO balance, or leave requests..."
          disabled={loading}
        />
        <button
          type="submit"
          className="btn-primary"
          disabled={loading || !question.trim()}
        >
          {loading ? "Sending..." : "Send"}
        </button>
      </form>
    </div>
  );
}

function submitMessageSafe(fn) {
  return fn;
}
