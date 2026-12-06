import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { hrApi } from "../api/hrApi";

export default function PTORequestForm({ onSubmitted }) {
  const { session, handleApiError } = useAuth();

  const [requestedDays, setRequestedDays] = useState(1);
  const [startDate, setStartDate] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const today = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());

  async function handleSubmit(e) {
    e.preventDefault();

    if (loading) return;

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const data = await hrApi.submitPTO(
        Number(requestedDays),
        startDate,
        session.token,
      );

      setResult(data);
    } catch (err) {
      if (!handleApiError(err)) {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  }

  const validation = result?.validation_summary;
  const notice = validation?.notice_assessment;

  return (
    <div className="dashboard-panel">
      <h2>Request Paid Time Off</h2>

      <p>
        Submit a PTO request for manager review. Your balance and policy
        requirements will be checked before submission.
      </p>

      <form className="pto-form" onSubmit={handleSubmit}>
        <label htmlFor="requestedDays">Number of leave days</label>

        <input
          id="requestedDays"
          type="number"
          min="1"
          step="1"
          value={requestedDays}
          onChange={(e) => setRequestedDays(e.target.value)}
          disabled={loading}
          required
        />

        <label htmlFor="startDate">Leave start date</label>

        <input
          id="startDate"
          type="date"
          min={today}
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          disabled={loading}
          required
        />

        <button type="submit" disabled={loading || !!result}>
          {loading
            ? "Validating and submitting..."
            : "Submit for Manager Approval"}
        </button>
      </form>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div className="request-result">
          <h3>Request submitted successfully</h3>

          <p>
            <strong>Request ID:</strong> {result.request_id}
          </p>

          <p>
            <strong>Status:</strong> {result.status}
          </p>

          <p>
            <strong>Requested days:</strong> {result.requested_days}
          </p>

          <p>
            <strong>Start date:</strong> {result.start_date}
          </p>

          {validation && (
            <div className="balance-grid">
              <div>
                <small>Available balance</small>
                <h2>{validation.available_days}</h2>
              </div>

              <div>
                <small>Requested days</small>
                <h2>{result.requested_days}</h2>
              </div>

              <div>
                <small>Remaining if approved</small>
                <h2>{validation.remaining_days_if_approved}</h2>
              </div>
            </div>
          )}

          {notice && (
            <div className="notice-box">
              <h4>Notice period assessment</h4>

              <p>Recommended notice: {notice.required_notice_days} days</p>

              <p>Actual notice: {notice.actual_notice_days} days</p>

              <p>
                {notice.recommended_notice_met
                  ? "Recommended notice period met."
                  : `Notice shortfall: ${notice.notice_shortfall_days} days.`}
              </p>
            </div>
          )}

          {validation?.policy_evidence?.length > 0 && (
            <details>
              <summary>View policy evidence</summary>

              {validation.policy_evidence.map((item, index) => (
                <div key={index} className="policy-evidence">
                  <strong>{item.section}</strong>

                  <p>Pages: {item.pages.join(", ")}</p>

                  <p style={{ whiteSpace: "pre-wrap" }}>{item.text}</p>
                </div>
              ))}
            </details>
          )}

          <p>
            Your request is awaiting manager review. Leave has not yet been
            approved.
          </p>

          <button type="button" onClick={onSubmitted}>
            View My Requests
          </button>
        </div>
      )}
    </div>
  );
}
