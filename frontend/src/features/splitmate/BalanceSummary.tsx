import type { Expense } from "../../api/expenses";
import type { GroupMember } from "../../api/groups";
import { balanceAmount, calculateBalances } from "./balances";
import "./balances.css";

export interface ExpenseSnapshot {
  expenses: Expense[];
  loading: boolean;
  error: boolean;
}

interface Props {
  snapshot: ExpenseSnapshot | null;
  userId: string | null;
  selected: boolean;
  members: GroupMember[];
}

function stateText(snapshot: ExpenseSnapshot | null, selected: boolean) {
  if (!selected) return "Select a group";
  if (!snapshot || snapshot.loading) return "Loading…";
  if (snapshot.error) return "Unavailable";
  return null;
}

export function BalanceSummary({ snapshot, userId, selected }: Props) {
  const status = stateText(snapshot, selected);
  const totals = calculateBalances(snapshot?.expenses ?? []);
  const current = userId === null ? undefined : totals.members.get(Number(userId));
  const net = current?.netCents ?? 0;
  return (
    <section className="summary-grid" aria-label="Group summary" aria-live="polite">
      <div className="summary-card">
        <span className="stat-label">Total group spending</span>
        <div className="stat-value balance-value">{status ?? balanceAmount(totals.totalCents)}</div>
        <small>Calculated from expenses</small>
      </div>
      <div className="summary-card">
        <span className="stat-label">You paid</span>
        <div className="stat-value balance-value">
          {status ?? (userId === null ? "Loading user…" : balanceAmount(current?.paidCents ?? 0))}
        </div>
        <small>Your recorded payments</small>
      </div>
      <div className="summary-card">
        <span className="stat-label">Your net balance</span>
        <div className="stat-value balance-value">
          {status ?? (userId === null ? "Loading user…" : balanceAmount(net))}
        </div>
        <small>
          {status || userId === null
            ? "Paid minus your share"
            : net > 0
              ? "You are owed"
              : net < 0
                ? "You owe"
                : "Settled up"}
        </small>
      </div>
    </section>
  );
}

export function MemberBalances({ snapshot, selected, members }: Props) {
  const status = stateText(snapshot, selected);
  const totals = calculateBalances(snapshot?.expenses ?? []);
  for (const member of members) {
    if (!totals.members.has(member.user_id)) {
      totals.members.set(member.user_id, {
        userId: member.user_id,
        name: member.name,
        paidCents: 0,
        shareCents: 0,
        netCents: 0,
      });
    }
  }
  return (
    <div aria-live="polite">
      {status ? (
        <p>
          {status}
          {snapshot?.error && " — retry expense history below."}
        </p>
      ) : (
        <ul className="member-balances" aria-label="Member balances">
          {[...totals.members.values()]
            .sort((a, b) => a.userId - b.userId)
            .map((member) => (
              <li key={member.userId}>
                <span>{member.name}</span>
                <strong>{balanceAmount(member.netCents)}</strong>
                <small>
                  {member.netCents > 0 ? "Is owed" : member.netCents < 0 ? "Owes" : "Settled up"}
                </small>
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}
