import { useState } from "react";
import "./App.css";

const API_BASE_URL = "http://127.0.0.1:8000";

function App() {
  const [employeeId, setEmployeeId] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState(null);
  const [loggedInEmployee, setLoggedInEmployee] = useState(null);
  const [loginError, setLoginError] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  async function handleLogin(e) {
    e.preventDefault();
    setLoginError("");
    setLoginLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          employee_id: employeeId.trim(),
          password,
        }),
      });

      if (!response.ok) {
        if (response.status === 401) {
          throw new Error("Invalid employee ID or password.");
        }
        throw new Error(`Login failed: ${response.status}`);
      }

      const data = await response.json();

      setToken(data.access_token);
      setLoggedInEmployee(data.employee_id);
      setPassword("");
      setMessages([]);
      setQuestion("");
    } catch (error) {
      setLoginError(error.message);
    } finally {
      setLoginLoading(false);
    }
  }

  function handleLogout() {
    setToken(null);
    setLoggedInEmployee(null);
    setEmployeeId("");
    setPassword("");
    setQuestion("");
    setMessages([]);
    setLoginError("");
  }

  async function sendMessage(e) {
    e.preventDefault();

    const text = question.trim();
    if (!text || loading || !token) return;

    setMessages((prev) => [...prev, { role: "user", content: text }]);

    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/chat/mcp`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ question: text }),
      });

      if (response.status === 401) {
        handleLogout();
        throw new Error("Your session expired. Please log in again.");
      }

      if (!response.ok) {
        throw new Error(`Chat request failed: ${response.status}`);
      }

      const data = await response.json();

      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.answer },
      ]);
    } catch (error) {
      // After a 401, logout already clears the conversation.
      if (error.message.includes("session expired")) {
        setLoginError(error.message);
      } else {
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

  if (!token) {
    return (
      <div className="chat-container">
        <header>
          <h1>Enterprise HR AI Assistant</h1>
          <p>Employee Sign In</p>
        </header>

        <form onSubmit={handleLogin} className="login-form">
          <h2>Login</h2>

          <input
            type="text"
            value={employeeId}
            onChange={(e) => setEmployeeId(e.target.value)}
            placeholder="Employee ID (E101 or E102)"
            autoComplete="username"
            required
          />

          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            autoComplete="current-password"
            required
          />

          {loginError && (
            <p className="login-error" role="alert">
              {loginError}
            </p>
          )}

          <button type="submit" disabled={loginLoading}>
            {loginLoading ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="chat-container">
      <header>
        <h1>Enterprise HR AI Assistant</h1>
        <p>Powered by RAG, tool calling, FastAPI and MCP</p>

        <div className="session-bar">
          <span>Signed in as {loggedInEmployee}</span>
          <button type="button" onClick={handleLogout}>
            Logout
          </button>
        </div>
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
