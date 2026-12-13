import { type FormEvent, useEffect, useId, useState } from "react";
import { editExpense } from "../../../api/editExpense";
import type { Expense } from "../../../api/expenses";
import { listMembers } from "../../../api/groups";
import { storedExpenseDate, todaySydney, validExpenseDate } from "../expenseDate";
import { DialogShell } from "./DialogShell";
import { amountInput, parseAmountCents } from "./money";
import { useExpenseMutation } from "./useExpenseMutation";

interface Props {
  expense: Expense;
  onCancel: () => void;
  onSaved: () => void;
}

export function EditStoredExpenseDialog({ expense, onCancel, onSaved }: Props) {
  const titleId = useId();
  const [expenseDate, setExpenseDate] = useState(() => storedExpenseDate(expense));
  const [description, setDescription] = useState(expense.description);
  const [amount, setAmount] = useState(amountInput(expense.amountCents));
  const [payer, setPayer] = useState(String(expense.payerId));
  const [shares, setShares] = useState<Record<string, string>>(
    Object.fromEntries(
      expense.splits.map((split) => [String(split.userId), amountInput(split.shareCents)]),
    ),
  );
  const [members, setMembers] = useState<Array<{ user_id: number; name: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [reload, setReload] = useState(0);
  const [validation, setValidation] = useState("");
  const { pending, error, run } = useExpenseMutation();
  // biome-ignore lint/correctness/useExhaustiveDependencies: reload retries the member request.
  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(false);
    listMembers(expense.groupId)
      .then((items) => {
        if (active) setMembers(items);
      })
      .catch(() => {
        if (active) setLoadError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [expense.groupId, reload]);

  function equalize() {
    const total = parseAmountCents(amount);
    const ids = Object.keys(shares)
      .map(Number)
      .sort((a, b) => a - b);
    if (total === null || ids.length === 0) {
      setValidation("Enter a valid amount and select at least one participant.");
      return;
    }
    setShares(
      Object.fromEntries(
        ids.map((id, index) => [
          String(id),
          amountInput(Math.floor(total / ids.length) + (index < total % ids.length ? 1 : 0)),
        ]),
      ),
    );
    setValidation("");
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (pending || loading || loadError) return;
    if (!validExpenseDate(expenseDate)) {
      setValidation("Choose a valid expense date.");
      return;
    }
    if (expenseDate > todaySydney()) {
      setValidation("Expense date cannot be in the future.");
      return;
    }
    const total = parseAmountCents(amount);
    if (!description.trim() || total === null) {
      setValidation("Enter a description and a positive amount with at most two decimal places.");
      return;
    }
    const splits = Object.entries(shares).map(([id, value]) => ({
      userId: Number(id),
      shareCents: /^0(?:\.0{1,2})?$/.test(value.trim()) ? 0 : parseAmountCents(value),
    }));
    if (
      !members.some((member) => member.user_id === Number(payer)) ||
      splits.some((split) => !members.some((member) => member.user_id === split.userId))
    ) {
      setValidation(
        "Payer and participants must be current group members. Remove unavailable participants.",
      );
      return;
    }
    if (
      !splits.length ||
      splits.some((split) => split.shareCents === null) ||
      splits.reduce((sum, split) => sum + (split.shareCents ?? 0), 0) !== total
    ) {
      setValidation(
        "Participant shares must be valid amounts and add up exactly to the expense amount.",
      );
      return;
    }
    setValidation("");
    void run(
      () =>
        editExpense(expense.groupId, expense.id, {
          expenseDate,
          description: description.trim(),
          amountCents: total,
          payerId: Number(payer),
          splits: splits.map((split) => ({
            userId: split.userId,
            shareCents: split.shareCents ?? 0,
          })),
        }),
      onSaved,
    );
  }

  const unavailable = Object.keys(shares).filter(
    (id) => !members.some((member) => member.user_id === Number(id)),
  );
  return (
    <DialogShell titleId={titleId} pending={pending} onCancel={onCancel}>
      <h2 id={titleId}>Edit expense</h2>
      {loading && <output>Loading group members…</output>}
      {loadError && (
        <p role="alert">
          Could not load group members.{" "}
          <button type="button" onClick={() => setReload((value) => value + 1)}>
            Retry members
          </button>
        </p>
      )}
      <form onSubmit={submit} noValidate>
        <fieldset disabled={pending || loading || loadError}>
          <label>
            Description
            <input value={description} onChange={(event) => setDescription(event.target.value)} />
          </label>
          <label>
            Expense date
            <input
              type="date"
              max={todaySydney()}
              onFocus={(event) => {
                event.currentTarget.max = todaySydney();
              }}
              required
              value={expenseDate}
              onChange={(event) => setExpenseDate(event.target.value)}
            />
          </label>
          <label>
            Amount (AUD)
            <input
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          </label>
          <label>
            Payer
            <select value={payer} onChange={(event) => setPayer(event.target.value)}>
              {!members.some((member) => String(member.user_id) === payer) && (
                <option value={payer}>Choose a current member</option>
              )}
              {members.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.name}
                </option>
              ))}
            </select>
          </label>
          <p>
            Keep the existing shares, enter custom amounts, or split equally among selected
            participants.
          </p>
          {members.map((member) => (
            <div key={member.user_id}>
              <label>
                <input
                  type="checkbox"
                  checked={String(member.user_id) in shares}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    setShares((old) => {
                      const next = { ...old };
                      if (checked) next[member.user_id] = "0.00";
                      else delete next[member.user_id];
                      return next;
                    });
                  }}
                />
                {member.name}
              </label>
              {String(member.user_id) in shares && (
                <label>
                  Share for {member.name}
                  <input
                    inputMode="decimal"
                    value={shares[member.user_id]}
                    onChange={(event) =>
                      setShares({
                        ...shares,
                        [member.user_id]: event.target.value,
                      })
                    }
                  />
                </label>
              )}
            </div>
          ))}
          {!loading &&
            unavailable.map((id) => (
              <p key={id}>
                Unavailable participant {id}{" "}
                <button
                  type="button"
                  onClick={() =>
                    setShares((old) => {
                      const next = { ...old };
                      delete next[id];
                      return next;
                    })
                  }
                >
                  Remove participant {id}
                </button>
              </p>
            ))}
          <button type="button" onClick={equalize}>
            Split equally
          </button>
        </fieldset>
        {validation && <p role="alert">{validation}</p>}
        {error && <p role="alert">{error}</p>}
        {pending && <output>Saving expense…</output>}
        <div className="expense-action-buttons">
          <button type="button" data-initial-focus disabled={pending} onClick={onCancel}>
            Cancel
          </button>
          <button
            type="submit"
            className="expense-action-primary"
            disabled={pending || loading || loadError}
          >
            {pending ? "Saving…" : "Save changes"}
          </button>
        </div>
      </form>
    </DialogShell>
  );
}
