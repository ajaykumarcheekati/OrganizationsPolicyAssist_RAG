const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8002";

async function request(path, { method = "GET", body, token } = {}) {
  const headers = {
    "Content-Type": "application/json",
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed (${response.status})`;

    const error = new Error(message);

    error.status = response.status;
    error.details = data?.detail;

    throw error;
  }

  return data;
}

export const hrApi = {
  login(employeeId, password) {
    return request("/auth/login", {
      method: "POST",
      body: {
        employee_id: employeeId,
        password,
      },
    });
  },

  chat(question, conversationId, token) {
    return request("/chat/agent", {
      method: "POST",
      token,
      body: {
        question,
        conversation_id: conversationId,
      },
    });
  },

  async chatStream(question, conversationId, token, onEvent) {
    const response = await fetch(`${BASE_URL}/chat/agent/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        question,
        conversation_id: conversationId,
      }),
    });

    if (!response.ok) {
      const data = await response.json().catch(() => null);
      const message =
        typeof data?.detail === "string"
          ? data.detail
          : `Request failed (${response.status})`;
      const error = new Error(message);
      error.status = response.status;
      error.details = data?.detail;
      throw error;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        const line = part.split("\n").find((l) => l.startsWith("data: "));
        if (!line) continue;
        const payload = JSON.parse(line.slice(6));
        onEvent(payload);
      }
    }
  },

  submitPTO(requestedDays, startDate, token) {
    return request("/pto/requests", {
      method: "POST",
      token,
      body: {
        requested_days: requestedDays,
        start_date: startDate,
      },
    });
  },

  listRequests(token) {
    return request("/pto/requests", {
      token,
    });
  },

  getRequest(requestId, token) {
    return request(`/pto/requests/${encodeURIComponent(requestId)}`, { token });
  },

  decideRequest(requestId, approved, comments, token) {
    return request(`/pto/requests/${encodeURIComponent(requestId)}/decision`, {
      method: "POST",
      token,
      body: {
        approved,
        comments,
      },
    });
  },
};
