import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { hrApi } from "../api/hrApi";

export default function ChatAssistant() {
  const { session, handleApiError } = useAuth();

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  async function sendMessage(e) {
    e.preventDefault();

    const text = question.trim();

    if (!text || loading) return;

    setMessages((prev) => [...prev, { role: "user", content: text }]);

    setQuestion("");
    setLoading(true);

    try {
      const data = await hrApi.chat(text, session.token);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
        },
      ]);
    } catch (error) {
      if (!handleApiError(error)) {
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content: `Error: ${error.message}`,
          },
        ]);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="welcome">
            Ask about HR policies, your PTO balance, or plan your upcoming
            leave.
          </div>
        )}

        {messages.map((msg, index) => (
          <div key={index} className={`message ${msg.role}`}>
            <strong>{msg.role === "user" ? "You" : "HR Assistant"}</strong>

            <div style={{ whiteSpace: "pre-wrap" }}>{msg.content}</div>
          </div>
        ))}

        {loading && (
          <div className="message assistant">
            <strong>HR Assistant</strong>
            <div>Analyzing your request...</div>
          </div>
        )}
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
