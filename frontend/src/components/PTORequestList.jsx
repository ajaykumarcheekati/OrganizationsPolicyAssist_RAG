import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { hrApi } from "../api/hrApi";

const STATUS_LABELS = {
  DRAFT: "Draft",
  WAITING_FOR_HUMAN: "Pending Manager Review",
  APPROVED: "Approved",
  REJECTED: "Rejected",
};

function normalizeRequests(data) {
  if (Array.isArray(data)) {
    return data;
  }

  if (Array.isArray(data?.requests)) {
    return data.requests;
  }

  if (data?.request_id) {
    return [data];
  }

  throw new Error("Unexpected request-list response.");
}

export default function PTORequestList() {
  const { session, handleApiError } = useAuth();

  const isManager = session.role === "manager";

  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [filter, setFilter] = useState("ALL");
  const [comments, setComments] = useState({});
  const [deciding, setDeciding] = useState(null);

  async function loadRequests() {
    setLoading(true);
    setError("");

    try {
      const data = await hrApi.listRequests(session.token);

      setRequests(normalizeRequests(data));
    } catch (err) {
      if (!handleApiError(err)) {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadRequests();
  }, [session.token]);

  async function handleDecision(requestId, approved) {
    if (deciding) return;

    const confirmed = window.confirm(
      approved ? "Approve this PTO request?" : "Reject this PTO request?",
    );

    if (!confirmed) return;

    setDeciding(requestId);
    setError("");
    setSuccess("");

    try {
      const updated = await hrApi.decideRequest(
        requestId,
        approved,
        comments[requestId] || "",
        session.token,
      );

      setRequests((prev) =>
        prev.map((request) =>
          request.request_id === requestId ? updated : request,
        ),
      );

      setSuccess(
        approved
          ? "PTO request approved successfully."
          : "PTO request rejected successfully.",
      );
    } catch (err) {
      if (!handleApiError(err)) {
        setError(err.message);

        if (err.status === 409) {
          await loadRequests();
          setError(err.message);
        }
      }
    } finally {
      setDeciding(null);
    }
  }

  const pendingCount = requests.filter(
    (r) => r.status === "WAITING_FOR_HUMAN",
  ).length;

  const approvedCount = requests.filter((r) => r.status === "APPROVED").length;

  const rejectedCount = requests.filter((r) => r.status === "REJECTED").length;

  const visibleRequests = requests.filter(
    (r) => filter === "ALL" || r.status === filter,
  );

  return (
    <div className="dashboard-panel">
      <div className="request-list-header">
        <h2>{isManager ? "Employee Leave Approvals" : "My PTO Requests"}</h2>

        <button
          type="button"
          onClick={loadRequests}
          disabled={loading || !!deciding}
        >
          Refresh
        </button>
      </div>

      <div className="balance-grid">
        <div>
          <small>Pending</small>
          <h2>{pendingCount}</h2>
        </div>

        <div>
          <small>Approved</small>
          <h2>{approvedCount}</h2>
        </div>

        <div>
          <small>Rejected</small>
          <h2>{rejectedCount}</h2>
        </div>
      </div>

      <div className="request-filter">
        <label htmlFor="statusFilter">Filter by status</label>

        <select
          id="statusFilter"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="ALL">All Requests</option>
          <option value="WAITING_FOR_HUMAN">Pending</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
        </select>
      </div>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="success-box" role="status">
          {success}
        </div>
      )}

      {loading && <p>Loading PTO requests...</p>}

      {!loading && !error && visibleRequests.length === 0 && (
        <p>No matching PTO requests found.</p>
      )}

      {!loading &&
        visibleRequests.map((request) => {
          const validation = request.validation_summary;

          const notice = validation?.notice_assessment;

          const isPending = request.status === "WAITING_FOR_HUMAN";

          return (
            <article className="pto-request-card" key={request.request_id}>
              <div className="request-list-header">
                <h3>PTO Request — {request.employee_id}</h3>

                <span className={`status-badge ${request.status}`}>
                  {STATUS_LABELS[request.status] || request.status}
                </span>
              </div>

              <p>
                <strong>Requested days:</strong> {request.requested_days}
              </p>

              <p>
                <strong>Start date:</strong> {request.start_date}
              </p>

              <small className="request-id">ID: {request.request_id}</small>

              {validation && (
                <div className="balance-grid">
                  <div>
                    <small>Balance at submission</small>
                    <h2>{validation.available_days}</h2>
                  </div>

                  <div>
                    <small>Requested</small>
                    <h2>{request.requested_days}</h2>
                  </div>

                  <div>
                    <small>Projected remaining</small>
                    <h2>{validation.remaining_days_if_approved}</h2>
                  </div>
                </div>
              )}

              {notice && (
                <div className="notice-box">
                  <strong>Notice assessment at submission</strong>

                  <p>Recommended: {notice.required_notice_days} days</p>

                  <p>Actual: {notice.actual_notice_days} days</p>

                  <p>
                    {notice.recommended_notice_met
                      ? "Recommended notice met."
                      : `Notice shortfall: ${notice.notice_shortfall_days} days.`}
                  </p>
                </div>
              )}

              {validation?.policy_evidence?.length > 0 && (
                <details>
                  <summary>View policy evidence</summary>

                  {validation.policy_evidence.map((item, index) => (
                    <div className="policy-evidence" key={index}>
                      <strong>{item.section}</strong>

                      <p>Pages: {item.pages.join(", ")}</p>

                      <p
                        style={{
                          whiteSpace: "pre-wrap",
                        }}
                      >
                        {item.text}
                      </p>
                    </div>
                  ))}
                </details>
              )}

              {request.reviewer_id && (
                <div className="decision-summary">
                  <p>
                    <strong>Reviewed by:</strong> {request.reviewer_id}
                  </p>

                  <p>
                    <strong>Comments:</strong>{" "}
                    {request.decision_comments || "None"}
                  </p>
                </div>
              )}

              {isManager && isPending && (
                <div className="manager-actions">
                  <label>Manager review comments</label>

                  <textarea
                    value={comments[request.request_id] || ""}
                    maxLength={1000}
                    placeholder="Confirm business coverage or provide rejection reason..."
                    disabled={!!deciding}
                    onChange={(e) =>
                      setComments((prev) => ({
                        ...prev,
                        [request.request_id]: e.target.value,
                      }))
                    }
                  />

                  <div className="decision-buttons">
                    <button
                      type="button"
                      className="reject-button"
                      disabled={!!deciding}
                      onClick={() => handleDecision(request.request_id, false)}
                    >
                      Reject
                    </button>

                    <button
                      type="button"
                      className="approve-button"
                      disabled={!!deciding}
                      onClick={() => handleDecision(request.request_id, true)}
                    >
                      Approve
                    </button>
                  </div>

                  {deciding === request.request_id && (
                    <p>Processing manager decision...</p>
                  )}
                </div>
              )}
            </article>
          );
        })}
    </div>
  );
}
