import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { type FairnessReportData, loadFairnessReport } from "../../api/fairnessReport";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { formatAmount } from "../splitmate/expense-actions/money";
import "./fairness-report.css";

function kilometres(metres: number) {
  return (metres / 1000).toLocaleString("en-AU", { maximumFractionDigits: 3 });
}

export function FairnessReport({
  groupId,
  refreshKey = 0,
  filtersTarget,
}: {
  groupId: number | null;
  refreshKey?: number;
  filtersTarget?: HTMLElement | null;
}) {
  const { userId } = useCurrentUser();
  if (groupId === null) return <p>Select a group to view its report.</p>;
  return (
    <ReportSession
      key={`${userId}:${groupId}`}
      groupId={groupId}
      refreshKey={refreshKey}
      filtersTarget={filtersTarget}
    />
  );
}

function ReportSession({
  groupId,
  refreshKey,
  filtersTarget,
}: {
  groupId: number;
  refreshKey: number;
  filtersTarget?: HTMLElement | null;
}) {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [report, setReport] = useState<FairnessReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const invalidRange = Boolean(start && end && start > end);
  const [attempt, setAttempt] = useState(0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: refreshKey reloads after ledger changes; attempt retries failed reads.
  useEffect(() => {
    let active = true;
    setReport(null);
    setLoading(true);
    setError(false);
    if (invalidRange) {
      setLoading(false);
      return;
    }
    loadFairnessReport(groupId, start, end)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch(() => {
        if (active) setError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [groupId, start, end, invalidRange, refreshKey, attempt]);

  const filters = (
    <div className="report-filters">
      <input
        aria-label="From"
        type="date"
        value={start}
        onChange={(e) => setStart(e.target.value)}
      />
      <input aria-label="To" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
    </div>
  );

  return (
    <section className="fairness-report" aria-label="Fairness Report">
      {filtersTarget ? createPortal(filters, filtersTarget) : filters}
      {invalidRange && <p role="alert">Start date must be on or before end date.</p>}
      {loading ? (
        <output>Loading fairness report…</output>
      ) : error ? (
        <p role="alert">
          Could not load fairness report.{" "}
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>
            Retry report
          </button>
        </p>
      ) : (
        !invalidRange &&
        report &&
        (report.tripCount === 0 ? (
          <p className="report-empty">No carpool trips in this date range.</p>
        ) : (
          <>
            <dl className="report-summary">
              <div>
                <dt>Trips</dt>
                <dd>{report.tripCount}</dd>
              </div>
              <div>
                <dt>Passenger distance</dt>
                <dd>{kilometres(report.totalDistanceMeters)} km</dd>
              </div>
              <div>
                <dt>Total cost</dt>
                <dd>{formatAmount(report.totalPaidCents)}</dd>
              </div>
            </dl>
            <div className="report-table-scroll">
              <table>
                <caption className="expense-visually-hidden">
                  Carpool fairness by member for the selected trip dates
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Member</th>
                    <th scope="col">Trips</th>
                    <th scope="col">Distance (km)</th>
                    <th scope="col">Paid</th>
                    <th scope="col">Share</th>
                    <th scope="col">Credit</th>
                  </tr>
                </thead>
                <tbody>
                  {report.members.map((member) => (
                    <tr key={member.userId}>
                      <th scope="row">
                        {member.name}
                        {!member.isCurrentMember && <small>Former member</small>}
                      </th>
                      <td>{member.tripCount}</td>
                      <td>{kilometres(member.distanceMeters)}</td>
                      <td>{formatAmount(member.paidCents)}</td>
                      <td>{formatAmount(member.shareCents)}</td>
                      <td>
                        {member.creditCents < 0 ? "−" : ""}
                        {formatAmount(Math.abs(member.creditCents))}
                        <small>
                          {member.creditCents > 0
                            ? "Is owed"
                            : member.creditCents < 0
                              ? "Owes"
                              : "Settled"}
                        </small>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ))
      )}
    </section>
  );
}
