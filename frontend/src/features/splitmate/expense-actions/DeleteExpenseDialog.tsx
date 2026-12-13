import { useId } from "react";
import { DialogShell } from "./DialogShell";
import { formatAmount } from "./money";
import type { ActionContext } from "./types";
import { useExpenseMutation } from "./useExpenseMutation";

interface Props extends Omit<ActionContext, "expense"> {
  expense: Pick<ActionContext["expense"], "id" | "groupId" | "description" | "amountCents"> & {
    tripId?: number | null;
  };
  onConfirm: () => Promise<void>;
  onDeleted: () => void;
}

export function DeleteExpenseDialog(props: Props) {
  return (
    <DeleteSession
      key={`${props.contextKey}:${props.expense.groupId}:${props.expense.id}`}
      {...props}
    />
  );
}

function DeleteSession({ expense, onCancel, onConfirm, onDeleted }: Props) {
  const titleId = useId();
  const { pending, error, run } = useExpenseMutation();
  return (
    <DialogShell titleId={titleId} pending={pending} onCancel={onCancel}>
      <h2 id={titleId}>Delete expense?</h2>
      <p>
        Delete <strong>{expense.description}</strong> ({formatAmount(expense.amountCents)})?
      </p>
      <p>This action cannot be undone.</p>
      {expense.tripId && <p>The trip and all passenger stops and mileage will also be deleted.</p>}
      {error && (
        <p className="expense-action-error" role="alert">
          {error}
        </p>
      )}
      {pending && <output>Deleting expense…</output>}
      <div className="expense-action-buttons">
        <button type="button" data-initial-focus disabled={pending} onClick={onCancel}>
          Cancel
        </button>
        <button
          type="button"
          className="expense-action-danger"
          disabled={pending}
          onClick={() => run(onConfirm, onDeleted)}
        >
          {pending ? "Deleting…" : error ? "Try again" : "Delete expense"}
        </button>
      </div>
    </DialogShell>
  );
}
