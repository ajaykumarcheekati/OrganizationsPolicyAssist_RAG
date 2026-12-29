import { AuthProvider, useAuth } from "./context/AuthContext";

import Login from "./components/Login";
import ChatAssistant from "./components/ChatAssistant";

import "./App.css";

function Dashboard() {
  const { session, logout } = useAuth();

  return (
    <div className="chat-container">
      <header>
        <h1>Enterprise HR AI Assistant</h1>

        <p>RAG · LangGraph · MCP · Human Approval</p>

        <div className="session-bar">
          <span>
            Signed in as {session.employeeId}
            {" · "}
            {session.role.toUpperCase()}
          </span>

          <button type="button" onClick={() => logout()}>
            Logout
          </button>
        </div>
      </header>

      <div className="chat-panel">
        <ChatAssistant />
      </div>
    </div>
  );
}

function AppContent() {
  const { session } = useAuth();

  if (!session) {
    return <Login />;
  }

  return <Dashboard key={`${session.employeeId}:${session.token}`} />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
