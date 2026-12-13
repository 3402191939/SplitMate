import { useEffect, useRef, useState } from "react";
import { ApiError } from "../../../api/client";
import { createExpense } from "../../../api/createExpense";
import { type GroupMember, listGroupMembers } from "../../../api/groups";
import { CarpoolExpenseForm } from "../../carpool/CarpoolExpenseForm";
import { todaySydney, validExpenseDate } from "../expenseDate";
import { equalShares, parseAmount } from "./money";
import "./record-expense.css";

export function RecordExpenseDialog({
  groupId,
  onClose,
  onSaved,
}: {
  groupId: number;
  onClose: () => void;
  onSaved: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const inFlight = useRef(false);
  const mounted = useRef(false);
  const [members, setMembers] = useState<GroupMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);
  const [loadError, setLoadError] = useState(false);
  const [expenseDate, setExpenseDate] = useState(todaySydney);
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [payer, setPayer] = useState("");
  const [mode, setMode] = useState("equal");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    mounted.current = true;
    dialog.current?.showModal();
    return () => {
      mounted.current = false;
    };
  }, []);

  // biome-ignore lint/correctness/useExhaustiveDependencies: retry reloads members after a failed request.
  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(false);
    listGroupMembers(groupId)
      .then((data) => {
        if (!active) return;
        const sorted = [...data].sort((a, b) => a.user_id - b.user_id);
        setMembers(sorted);
        setPayer(String(sorted[0]?.user_id ?? ""));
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
  }, [groupId, retry]);

  const cents = parseAmount(amount);
  const splits = equalShares(
    cents ?? 0,
    members.map((member) => member.user_id),
  );
  const sum = splits.reduce((total, split) => total + (split.shareCents ?? 0), 0);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (inFlight.current) return;
    setError("");
    if (!validExpenseDate(expenseDate)) {
      setError("Choose a valid expense date.");
      return;
    }
    if (expenseDate > todaySydney()) {
      setError("Expense date cannot be in the future.");
      return;
    }
    if (!description.trim()) {
      setError("Enter a description.");
      return;
    }
    if (cents === null || cents <= 0) {
      setError("Enter a positive amount with at most two decimal places.");
      return;
    }
    if (!members.length || !members.some((member) => member.user_id === Number(payer))) {
      setError("Choose a payer from this group.");
      return;
    }
    if (splits.some((split) => split.shareCents === null) || sum !== cents) {
      setError("Enter valid shares that add up to the total amount.");
      return;
    }
    inFlight.current = true;
    setSaving(true);
    try {
      await createExpense(groupId, {
        expenseDate,
        description: description.trim(),
        amountCents: cents,
        payerId: Number(payer),
        splits: splits.map((split) => ({
          userId: split.userId,
          shareCents: split.shareCents ?? 0,
        })),
      });
      if (mounted.current) onSaved();
    } catch (err) {
      if (mounted.current)
        setError(
          err instanceof ApiError && err.status === 404
            ? "This group is no longer available to you. Close this form and select a group again."
            : err instanceof ApiError && err.status === 422
              ? "The expense is no longer valid. Group membership may have changed; reopen this form to refresh members."
              : "Could not confirm the save. Check expense history before retrying to avoid a duplicate.",
        );
    } finally {
      inFlight.current = false;
      if (mounted.current) setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      className="record-expense-dialog"
      aria-labelledby="record-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!inFlight.current && !saving) onClose();
      }}
    >
      <h2 id="record-title">Record expense</h2>
      {loading ? (
        <output>Loading group members…</output>
      ) : loadError ? (
        <div role="alert">
          <p>Could not load group members.</p>
          <button type="button" onClick={() => setRetry(retry + 1)}>
            Retry
          </button>
        </div>
      ) : members.length === 0 ? (
        <p role="alert">Add group members before recording an expense.</p>
      ) : mode === "custom" ? (
        <CarpoolExpenseForm
          groupId={groupId}
          initial={{ description, amount, expenseDate }}
          onEqualMode={(draft) => {
            setDescription(draft.description);
            setAmount(draft.amount);
            setExpenseDate(draft.expenseDate);
            setMode("equal");
          }}
          onPending={setSaving}
          onSaved={onSaved}
        />
      ) : (
        <form onSubmit={submit}>
          <fieldset disabled={saving}>
            <label htmlFor="record-description">Description</label>
            <input
              id="record-description"
              value={description}
              maxLength={1000}
              required
              onChange={(event) => setDescription(event.target.value)}
            />
            <label htmlFor="record-date">Expense date</label>
            <input
              id="record-date"
              type="date"
              max={todaySydney()}
              onFocus={(event) => {
                event.currentTarget.max = todaySydney();
              }}
              required
              value={expenseDate}
              onChange={(event) => setExpenseDate(event.target.value)}
            />
            <label htmlFor="record-amount">Amount (AUD)</label>
            <input
              id="record-amount"
              inputMode="decimal"
              placeholder="0.00"
              value={amount}
              required
              onChange={(event) => setAmount(event.target.value)}
            />
            <label htmlFor="record-payer">Payer</label>
            <select
              id="record-payer"
              value={payer}
              onChange={(event) => setPayer(event.target.value)}
            >
              {members.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.name}
                </option>
              ))}
            </select>
            <label htmlFor="record-mode">Split mode</label>
            <select id="record-mode" value={mode} onChange={(event) => setMode(event.target.value)}>
              <option value="equal">Equal split</option>
              <option value="custom">Custom split</option>
            </select>
            {error && (
              <p role="alert" className="form-error">
                {error}
              </p>
            )}
            <button className="button primary" type="submit">
              {saving ? "Saving…" : "Save expense"}
            </button>
          </fieldset>
        </form>
      )}
      <button className="button record-cancel" type="button" disabled={saving} onClick={onClose}>
        Cancel
      </button>
    </dialog>
  );
}
