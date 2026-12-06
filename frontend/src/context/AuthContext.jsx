import { createContext, useContext, useState } from "react";
import { hrApi } from "../api/hrApi";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [sessionError, setSessionError] = useState("");

  async function login(employeeId, password) {
    setSessionError("");

    const data = await hrApi.login(employeeId, password);

    if (!["employee", "manager"].includes(data.role)) {
      throw new Error("Invalid or missing user role.");
    }

    setSession({
      token: data.access_token,
      employeeId: data.employee_id,
      role: data.role,
    });
  }

  function logout(message = "") {
    setSession(null);
    setSessionError(message);
  }

  function handleApiError(error) {
    if (error.status === 401) {
      logout("Your session expired. Please log in again.");
      return true;
    }

    return false;
  }

  return (
    <AuthContext.Provider
      value={{
        session,
        sessionError,
        login,
        logout,
        handleApiError,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth requires AuthProvider");
  }

  return context;
}
