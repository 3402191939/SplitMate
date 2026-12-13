import { useEffect, useState } from "react";
import { type Expense, listExpenses } from "../../api/expenses";

type Props = {
  /** The selected group's ID; null means a group has not been selected yet. */
  groupId: number | null;
  /** Increase this after an expense is created, edited, or deleted. */
  refreshKey?: number;
};

const aud = new Intl.NumberFormat("en-AU", {
  style: "currency",
  currency: "AUD",
});

export function ExpenseHistory({ groupId, refreshKey = 0 }: Props) {
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // biome-ignore lint/correctness/useExhaustiveDependencies: refreshKey intentionally triggers a reload after expense mutations.
  useEffect(() => {
    if (groupId === null) {
      setExpenses([]);
      setLoading(false);
      setError(null);
      return;
    }

    let isCurrentRequest = true;
    setLoading(true);
    setError(null);

    listExpenses(groupId)
      .then((loadedExpenses) => {
        if (isCurrentRequest) setExpenses(loadedExpenses);
      })
      .catch((requestError: unknown) => {
        if (isCurrentRequest) setError(String(requestError));
      })
      .finally(() => {
        if (isCurrentRequest) setLoading(false);
      });

    return () => {
      isCurrentRequest = false;
    };
  }, [groupId, refreshKey]);

  if (groupId === null) {
    return (
      <div className="empty-state">
        <h3>Select a group to view its expenses.</h3>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="empty-state">
        <output>Loading expenses…</output>
      </div>
    );
  }

  if (error) {
    return (
      <div className="empty-state" role="alert">
        <h3>Could not load expenses.</h3>
        <p>{error}</p>
      </div>
    );
  }

  if (expenses.length === 0) {
    return (
      <div className="empty-state">
        <h3>No expenses recorded yet.</h3>
      </div>
    );
  }

  return (
    <ul className="expense-history-list" aria-label="Group expense history">
      {expenses.map((expense) => (
        <li className="expense-history-row" key={expense.id}>
          <div>
            <h3>{expense.description}</h3>
            <p>Paid by {expense.payerName}</p>
            {expense.splits.length > 0 ? (
              <p>
                Split between{" "}
                {expense.splits
                  .map((split) => `${split.userName} (${aud.format(split.shareCents / 100)})`)
                  .join(", ")}
              </p>
            ) : (
              <p>No splits recorded.</p>
            )}
          </div>
          <strong>{aud.format(expense.amountCents / 100)}</strong>
        </li>
      ))}
    </ul>
  );
}
