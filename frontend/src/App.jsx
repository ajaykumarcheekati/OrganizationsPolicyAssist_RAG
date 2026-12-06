import { useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";

import Login from "./components/Login";
import ChatAssistant from "./components/ChatAssistant";
import PTORequestForm from "./components/PTORequestForm";
import PTORequestList from "./components/PTORequestList";

import "./App.css";

function Dashboard() {
  const { session, logout } = useAuth();

  const [activeTab, setActiveTab] = useState(
    session.role === "manager" ? "approvals" : "chat",
  );

  const tabs =
    session.role === "employee"
      ? [
          { id: "chat", label: "AI Assistant" },
          { id: "submit", label: "Request PTO" },
          { id: "requests", label: "My Requests" },
        ]
      : [{ id: "approvals", label: "Leave Approvals" }];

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

      <nav className="dashboard-tabs">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            className={activeTab === tab.id ? "active" : ""}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {/* Employee dashboard */}
      {session.role === "employee" && (
        <>
          <div hidden={activeTab !== "chat"} className="chat-panel">
            <ChatAssistant />
          </div>

          {activeTab === "submit" && (
            <PTORequestForm onSubmitted={() => setActiveTab("requests")} />
          )}

          {activeTab === "requests" && (
            <div className="dashboard-panel">
              <PTORequestList />
            </div>
          )}
        </>
      )}

      {/* Manager dashboard */}
      {session.role === "manager" && activeTab === "approvals" && (
        <div className="dashboard-panel">
          <PTORequestList />
        </div>
      )}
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
