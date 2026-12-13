import { useEffect, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { deleteExpense } from "../../api/deleteExpense";
import { type Expense, listExpenses } from "../../api/expenses";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { CarpoolExpenseDialog } from "../carpool/CarpoolExpenseForm";
import { DeleteExpenseDialog } from "./expense-actions/DeleteExpenseDialog";
import { EditStoredExpenseDialog } from "./expense-actions/EditStoredExpenseDialog";
import { formatAmount } from "./expense-actions/money";

import { displayExpenseDate, storedExpenseDate } from "./expenseDate";

import type { ExpenseSnapshot } from "./BalanceSummary";

interface Props {
  onChanged?: () => void;
  onSnapshot?: (snapshot: ExpenseSnapshot) => void;
  groupId: number | null;
  refreshKey?: number;
}

export function DeletableExpenseHistory({ groupId, refreshKey = 0, onSnapshot, onChanged }: Props) {
  const { userId } = useCurrentUser();
  if (groupId === null) return <p>Select a group to view its expenses.</p>;
  // Remount immediately on identity/group changes; old requests cannot affect this view.
  return (
    <HistorySession
      key={`${userId}:${groupId}:${refreshKey}`}
      onSnapshot={onSnapshot}
      onChanged={onChanged}
      groupId={groupId}
      contextKey={userId ?? "default-user"}
    />
  );
}

function HistorySession({
  groupId,
  contextKey,
  onChanged,
  onSnapshot,
}: {
  groupId: number;
  contextKey: string;
  onChanged?: () => void;
  onSnapshot?: (snapshot: ExpenseSnapshot) => void;
}) {
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [selected, setSelected] = useState<Expense | null>(null);
  const [editing, setEditing] = useState<Expense | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const [accessLost, setAccessLost] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const focusAfterDelete = useRef(false);
  useEffect(() => {
    onSnapshot?.({ expenses, loading, error: Boolean(error) });
  }, [expenses, loading, error, onSnapshot]);

  useEffect(() => {
    if (selected === null && focusAfterDelete.current) {
      focusAfterDelete.current = false;
      heading.current?.focus();
    }
  }, [selected]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: reload intentionally refetches history.
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    listExpenses(groupId)
      .then((items) => {
        if (!active) return;
        setExpenses(items);
        setAccessLost(false);
      })
      .catch((failure: unknown) => {
        if (!active) return;
        setError("Could not refresh expense history. Retry to load current records.");
        if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) {
          setExpenses([]);
          setAccessLost(true);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [groupId, reload]);

  function deleted() {
    if (!selected) return;
    setExpenses((items) => items.filter((item) => item.id !== selected.id));
    focusAfterDelete.current = true;
    setSelected(null);
    setNotice("Expense deleted.");
    onChanged?.();
    setReload((value) => value + 1);
  }

  return (
    <section aria-label="Expense records">
      <h3 className="expense-visually-hidden" ref={heading} tabIndex={-1}>
        Group expenses
      </h3>
      {notice && (
        <output className="expense-history-notice" aria-live="polite">
          {notice}
        </output>
      )}
      {loading && <output>Loading expenses…</output>}
      {error && (
        <div role="alert">
          <p>{error}</p>
          <button type="button" disabled={loading} onClick={() => setReload((value) => value + 1)}>
            Retry refresh
          </button>
        </div>
      )}
      {!loading && !error && expenses.length === 0 && (
        <p className="expense-empty-state">No expenses recorded yet.</p>
      )}
      <ul className="expense-history-list" aria-label="Group expense history">
        {expenses.map((expense) => (
          <li className="expense-history-row" key={expense.id}>
            <div>
              <h3>{expense.description}</h3>
              {expense.tripId && <p>Custom · Carpool</p>}
              <p>Paid by {expense.payerName}</p>
              <p>
                <time dateTime={storedExpenseDate(expense) || undefined}>
                  {displayExpenseDate(storedExpenseDate(expense))}
                </time>
              </p>
            </div>
            <strong>{formatAmount(expense.amountCents)}</strong>
            <div className="expense-row-actions">
              <button
                className="expense-row-edit"
                type="button"
                disabled={loading || Boolean(error) || accessLost}
                aria-label={`Edit ${expense.description}`}
                onClick={() => setEditing(expense)}
              >
                Edit
              </button>
              <button
                type="button"
                disabled={loading || Boolean(error) || accessLost}
                className="expense-row-delete"
                aria-label={`Delete ${expense.description}`}
                onClick={() => setSelected(expense)}
              >
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
      {editing && (
        <EditHistoryExpense
          key={editing.id}
          expense={editing}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setNotice("Expense updated.");
            onChanged?.();
            setReload((value) => value + 1);
          }}
        />
      )}
      {selected && (
        <DeleteExpenseDialog
          expense={{
            id: selected.id,
            groupId,
            description: selected.description,
            amountCents: selected.amountCents,
            tripId: selected.tripId,
          }}
          contextKey={contextKey}
          onCancel={() => setSelected(null)}
          onConfirm={() => deleteExpense(groupId, selected.id)}
          onDeleted={deleted}
        />
      )}
    </section>
  );
}

function EditHistoryExpense(props: {
  expense: Expense;
  onCancel: () => void;
  onSaved: () => void;
}) {
  return props.expense.tripId ? (
    <CarpoolExpenseDialog {...props} />
  ) : (
    <EditStoredExpenseDialog {...props} />
  );
}
