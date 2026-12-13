import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  type CarpoolTrip,
  type Location,
  listCarpoolTrips,
  listLocations,
  previewRoute,
} from "../../api/carpool";
import { ApiError, apiFetch } from "../../api/client";
import type { Expense } from "../../api/expenses";
import { listGroupMembers } from "../../api/groups";
import { listUsers } from "../../api/users";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { DialogShell } from "../splitmate/expense-actions/DialogShell";
import { amountInput, parseAmountCents } from "../splitmate/expense-actions/money";
import { todaySydney, validExpenseDate } from "../splitmate/expenseDate";
import "./carpool-entry.css";

interface Draft {
  description: string;
  expenseDate: string;
  amount: string;
}

function message(cause: unknown): string {
  if (cause instanceof ApiError) {
    try {
      const detail = JSON.parse(cause.message).detail;
      if (typeof detail === "string") return detail;
    } catch {
      /* Use the readable fallback below. */
    }
  }
  return "Could not confirm the save. Check expense history before trying again.";
}

export function CarpoolExpenseDialog({
  expense,
  onCancel,
  onSaved,
}: {
  expense: Expense;
  onCancel: () => void;
  onSaved: () => void;
}) {
  const [pending, setPending] = useState(false);
  return (
    <DialogShell titleId="edit-carpool-title" pending={pending} onCancel={onCancel}>
      <h2 id="edit-carpool-title">Edit carpool expense</h2>
      <CarpoolExpenseForm
        groupId={expense.groupId}
        expense={expense}
        onSaved={onSaved}
        onPending={setPending}
      />
      <button type="button" disabled={pending} onClick={onCancel}>
        Cancel
      </button>
    </DialogShell>
  );
}

export function CarpoolExpenseForm({
  groupId,
  expense,
  initial,
  onEqualMode,
  onPending,
  onSaved,
}: {
  groupId: number;
  expense?: Expense;
  initial?: Draft;
  onEqualMode?: (draft: Draft) => void;
  onPending: (value: boolean) => void;
  onSaved: () => void;
}) {
  const { userId } = useCurrentUser();
  const [actorId, setActorId] = useState(Number(userId));
  const [locations, setLocations] = useState<Location[]>([]);
  const [trips, setTrips] = useState<CarpoolTrip[]>([]);
  const [members, setMembers] = useState<Array<{ user_id: number; name: string }>>([]);
  const tripId = String(expense?.tripId ?? "");
  const [description, setDescription] = useState(
    expense?.description ?? initial?.description ?? "",
  );
  const [expenseDate, setExpenseDate] = useState(
    expense?.expenseDate ?? initial?.expenseDate ?? todaySydney(),
  );
  const [amount, setAmount] = useState(
    expense ? amountInput(expense.amountCents) : (initial?.amount ?? ""),
  );
  const [payer, setPayer] = useState(String(expense?.payerId ?? userId ?? ""));
  const [pickup, setPickup] = useState("");
  const [dropoff, setDropoff] = useState("");
  const [distance, setDistance] = useState<number | null>(null);
  const [previewError, setPreviewError] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);

  // biome-ignore lint/correctness/useExhaustiveDependencies: attempt retries loading after a failure.
  useEffect(() => {
    let current = true;
    setLoading(true);
    setLoadError(false);
    Promise.all([
      listLocations(),
      expense ? listCarpoolTrips(groupId) : Promise.resolve([]),
      listGroupMembers(groupId),
      listUsers(),
    ])
      .then(([places, records, people, users]) => {
        if (!current) return;
        const id = userId ? Number(userId) : (users[0]?.id ?? 0);
        setActorId(id);
        setLocations(places);
        setTrips(records);
        setMembers(people);
        if (!expense) setPayer(String(id));
      })
      .catch(() => {
        if (current) setLoadError(true);
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [groupId, userId, expense, attempt]);

  const selectedTrip = trips.find((trip) => String(trip.id) === tripId);
  useEffect(() => {
    const own = selectedTrip?.passengers.find((person) => person.userId === actorId);
    setPickup(own ? String(own.pickupLocationId) : "");
    setDropoff(own ? String(own.dropoffLocationId) : "");
    if (selectedTrip) setExpenseDate(selectedTrip.tripDate);
  }, [selectedTrip, actorId]);

  useEffect(() => {
    let current = true;
    setDistance(null);
    setPreviewError("");
    if (pickup && dropoff) {
      if (pickup === dropoff) setPreviewError("Choose different pickup and drop-off stops.");
      else
        previewRoute(Number(pickup), Number(dropoff))
          .then((route) => {
            if (current) setDistance(route.totalDistanceMeters);
          })
          .catch(() => {
            if (current)
              setPreviewError(
                "Could not calculate this distance. Choose connected stops or try again.",
              );
          });
    }
    return () => {
      current = false;
    };
  }, [pickup, dropoff]);

  const ownName = members.find((member) => member.user_id === actorId)?.name ?? "Current user";
  const passengerIds = new Set([actorId, ...(selectedTrip?.passengers.map((p) => p.userId) ?? [])]);
  const payers = members.filter((member) => passengerIds.has(member.user_id));
  const missingTrip = Boolean(tripId) && !loading && !selectedTrip;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy.current || loading || loadError || missingTrip) return;
    const cents = parseAmountCents(amount);
    if (
      !description.trim() ||
      !validExpenseDate(expenseDate) ||
      expenseDate > todaySydney() ||
      cents === null
    ) {
      setError("Enter a title, a valid date up to today, and a positive AUD amount.");
      return;
    }
    if (
      !pickup ||
      !dropoff ||
      pickup === dropoff ||
      (!expense && !payers.some((p) => p.user_id === Number(payer)))
    ) {
      setError("Choose different pickup and drop-off stops and a registered passenger as payer.");
      return;
    }
    busy.current = true;
    setPending(true);
    onPending(true);
    setError("");
    try {
      await apiFetch(`/groups/${groupId}/carpool/entries${expense ? `/${expense.id}` : ""}`, {
        method: expense ? "PUT" : "POST",
        body: JSON.stringify({
          ...(!expense
            ? {
                description: description.trim(),
                amountCents: cents,
                payerId: Number(payer),
                expenseDate,
              }
            : {}),
          pickupLocationId: Number(pickup),
          dropoffLocationId: Number(dropoff),
        }),
      });
      if (active.current) onSaved();
    } catch (cause) {
      if (active.current) setError(message(cause));
    } finally {
      busy.current = false;
      if (active.current) {
        setPending(false);
        onPending(false);
      }
    }
  }

  return (
    <form className="carpool-entry-form" onSubmit={submit}>
      {loading && <output>Loading carpool data…</output>}
      {loadError && (
        <p role="alert">
          Could not load carpool data.{" "}
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>
            Retry
          </button>
        </p>
      )}
      {missingTrip && (
        <p role="alert">This trip is no longer available. Close and refresh expense history.</p>
      )}
      <fieldset disabled={pending || loading || loadError || missingTrip}>
        <label>
          Description (title)
          <input
            required
            maxLength={1000}
            value={description}
            readOnly={Boolean(expense)}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
        <label>
          Expense date
          <input
            required
            type="date"
            max={todaySydney()}
            value={expenseDate}
            readOnly={Boolean(selectedTrip)}
            onChange={(e) => setExpenseDate(e.target.value)}
          />
        </label>
        <label>
          Amount (AUD)
          <input
            required
            inputMode="decimal"
            value={amount}
            readOnly={Boolean(expense)}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
        <label>
          Payer
          <select
            value={payer}
            disabled={Boolean(expense)}
            onChange={(e) => setPayer(e.target.value)}
          >
            {!payers.some((p) => String(p.user_id) === payer) && (
              <option value={payer}>{expense?.payerName ?? "Choose a registered passenger"}</option>
            )}
            {payers.map((member) => (
              <option key={member.user_id} value={member.user_id}>
                {member.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Split mode
          <select
            value="custom"
            disabled={Boolean(expense)}
            onChange={() => onEqualMode?.({ description, amount, expenseDate })}
          >
            <option value="equal">Equal split</option>
            <option value="custom">Custom split</option>
          </select>
        </label>
        <h3>Carpool</h3>
        {selectedTrip && (
          <p>
            Trip: {selectedTrip.description} · {selectedTrip.tripDate}
          </p>
        )}
        <p>
          Recording stops for <strong>{ownName}</strong>. Switch the page user to add another
          passenger through Edit.
        </p>
        <label>
          Your pickup
          <select required value={pickup} onChange={(e) => setPickup(e.target.value)}>
            <option value="">Choose a stop</option>
            {locations.map((place) => (
              <option key={place.id} value={place.id}>
                {place.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Your drop-off
          <select required value={dropoff} onChange={(e) => setDropoff(e.target.value)}>
            <option value="">Choose a stop</option>
            {locations.map((place) => (
              <option key={place.id} value={place.id}>
                {place.name}
              </option>
            ))}
          </select>
        </label>
        {distance !== null && <output>Your distance: {distance / 1000} km</output>}
        {previewError && <output>{previewError}</output>}
        {selectedTrip && (
          <ul aria-label="Registered passengers">
            {selectedTrip.passengers.map((p) => (
              <li key={p.userId}>
                {p.userName}: {p.distanceMeters / 1000} km
              </li>
            ))}
          </ul>
        )}
        <p>
          Saving your stops recalculates every expense in this trip using all registered passenger
          distances.
        </p>
        <button className="button primary" type="submit">
          {pending ? "Saving…" : expense ? "Save changes" : "Save expense"}
        </button>
      </fieldset>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
