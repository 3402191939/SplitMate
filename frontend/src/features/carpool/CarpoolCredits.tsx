import { useEffect, useState } from "react";
import { type CarpoolCredit, listCarpoolCredits } from "../../api/carpoolExpenses";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { formatAmount } from "../splitmate/expense-actions/money";
import "./carpool-expenses.css";

export function CarpoolCredits({
  groupId,
  refreshKey = 0,
}: { groupId: number; refreshKey?: number }) {
  const { userId } = useCurrentUser();
  return <CreditSession key={`${userId}:${groupId}:${refreshKey}`} groupId={groupId} />;
}

function CreditSession({ groupId }: { groupId: number }) {
  const [members, setMembers] = useState<CarpoolCredit[] | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: attempt explicitly retries the read.
  useEffect(() => {
    let active = true;
    setMembers(null);
    setError(false);
    listCarpoolCredits(groupId)
      .then((data) => {
        if (active) setMembers(data.members);
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
    };
  }, [groupId, attempt]);
  return (
    <section className="carpool-credit-card" aria-label="Carpool credits">
      <div className="carpool-credit-description">
        <h2>each credits</h2>
        <p>
          Cumulative carpool payments minus mileage-based shares across all trips in this group.
        </p>
        <p>Positive: is owed. Negative: owes. Ordinary group expenses are excluded.</p>
      </div>
      {error ? (
        <div role="alert">
          Could not load carpool credits.{" "}
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>
            Retry credits
          </button>
        </div>
      ) : members === null ? (
        <output>Loading carpool credits…</output>
      ) : (
        <div className="carpool-table-scroll">
          <table>
            <caption className="expense-visually-hidden">
              Cumulative carpool credits by member
            </caption>
            <thead>
              <tr>
                <th scope="col">Member</th>
                <th scope="col">Paid</th>
                <th scope="col">Share</th>
                <th scope="col">Credit</th>
              </tr>
            </thead>
            <tbody>
              {members.map((member) => (
                <tr key={member.userId}>
                  <th scope="row">{member.name}</th>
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
      )}
    </section>
  );
}
