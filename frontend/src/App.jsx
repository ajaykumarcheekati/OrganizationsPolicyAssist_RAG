import { useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000/chat/mcp";

function App() {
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
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ question: text }),
      });

      if (!response.ok) {
        throw new Error(`Chat request failed: ${response.status}`);
      }

      const data = await response.json();
      const assistantAnswer = data.answer;

      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.answer },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Error: ${error.message}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat-container">
      <header>
        <h1>Enterprise HR AI Assistant</h1>
        <p>Powered by RAG, tool calling and FastAPI also MCP</p>
      </header>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="welcome">
            Ask me about HR policies or your leave balance.
          </div>
        )}

        {messages.map((msg, index) => (
          <div key={index} className={`message ${msg.role}`}>
            <strong>{msg.role === "user" ? "You" : "HR Assistant"}</strong>
            <div>{msg.content}</div>
          </div>
        ))}

        {loading && (
          <div className="message assistant">
            <strong>HR Assistant</strong>
            <div>Thinking...</div>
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
    </div>
  );
}

export default App;
