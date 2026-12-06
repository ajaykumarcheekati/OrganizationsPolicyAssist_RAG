import { useState } from "react";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login, sessionError } = useAuth();

  const [employeeId, setEmployeeId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleLogin(e) {
    e.preventDefault();

    setError("");
    setLoading(true);

    try {
      await login(employeeId.trim(), password);
      setPassword("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat-container">
      <header>
        <h1>Enterprise HR AI Assistant</h1>
        <p>Employee and Manager Sign In</p>
      </header>

      <form onSubmit={handleLogin} className="login-form">
        <h2>Login</h2>

        <input
          type="text"
          value={employeeId}
          onChange={(e) => setEmployeeId(e.target.value)}
          placeholder="Employee or Manager ID"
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

        {(error || sessionError) && (
          <p className="login-error" role="alert">
            {error || sessionError}
          </p>
        )}

        <button type="submit" disabled={loading}>
          {loading ? "Signing in..." : "Sign In"}
        </button>
      </form>
    </div>
  );
}
