import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { listCarpoolTrips, listLocations, previewRoute } from "../src/api/carpool";
import { apiFetch } from "../src/api/client";
import { createExpense } from "../src/api/createExpense";
import { listGroupMembers } from "../src/api/groups";
import { listUsers } from "../src/api/users";
import { RecordExpenseDialog } from "../src/features/splitmate/record-expense/RecordExpenseDialog";
import { equalShares, parseAmount } from "../src/features/splitmate/record-expense/money";

vi.mock("../src/api/createExpense", () => ({ createExpense: vi.fn() }));
vi.mock("../src/api/groups", () => ({ listGroupMembers: vi.fn() }));
vi.mock("../src/api/carpool");
vi.mock("../src/api/users");
vi.mock("../src/api/client", async (original) => ({
  ...(await original<object>()),
  apiFetch: vi.fn(),
}));
vi.mock("../src/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({ userId: "1" }),
}));
const members = [1, 2].map((id) => ({
  id,
  group_id: 7,
  user_id: id,
  name: `Member ${id}`,
  email: "",
  created_at: "",
}));
beforeEach(() => {
  vi.resetAllMocks();
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  vi.mocked(listGroupMembers).mockResolvedValue(members);
  vi.mocked(createExpense).mockResolvedValue({ id: 9 });
  vi.mocked(listLocations).mockResolvedValue([
    { id: 1, name: "Central" },
    { id: 2, name: "Kensington" },
  ]);
  vi.mocked(listCarpoolTrips).mockResolvedValue([]);
  vi.mocked(listUsers).mockResolvedValue([]);
  vi.mocked(previewRoute).mockResolvedValue({
    stops: [],
    segments: [],
    totalDistanceMeters: 5520,
  });
  vi.mocked(apiFetch).mockResolvedValue({ id: 9, tripId: 41 });
});

test("equal split preserves every cent, including amounts smaller than the member count", () => {
  expect(equalShares(1001, [2, 1])).toEqual([
    { userId: 1, shareCents: 501 },
    { userId: 2, shareCents: 500 },
  ]);
  expect(equalShares(1, [1, 2, 3]).map((split) => split.shareCents)).toEqual([1, 0, 0]);
  expect(parseAmount("10.01")).toBe(1001);
  for (const input of ["1.001", "-1", "1e2", "", "21474836.48"])
    expect(parseAmount(input)).toBeNull();
});

async function form() {
  const onSaved = vi.fn();
  const onClose = vi.fn();
  const view = render(<RecordExpenseDialog groupId={7} onSaved={onSaved} onClose={onClose} />);
  fireEvent.change(await screen.findByLabelText("Description"), {
    target: { value: "Dinner" },
  });
  fireEvent.change(screen.getByLabelText("Amount (AUD)"), {
    target: { value: "10.01" },
  });
  return { ...view, onSaved, onClose };
}

test("saves equal shares and selected payer, then requests history refresh", async () => {
  const { onSaved } = await form();
  fireEvent.change(screen.getByLabelText("Expense date"), {
    target: { value: "2024-02-29" },
  });
  fireEvent.change(screen.getByLabelText("Payer"), { target: { value: "2" } });
  fireEvent.click(screen.getByText("Save expense"));
  await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1));
  expect(createExpense).toHaveBeenCalledWith(7, {
    expenseDate: "2024-02-29",
    description: "Dinner",
    amountCents: 1001,
    payerId: 2,
    splits: [
      { userId: 1, shareCents: 501 },
      { userId: 2, shareCents: 500 },
    ],
  });
});

test("custom mode records carpool stops instead of manual monetary shares", async () => {
  await form();
  fireEvent.change(screen.getByLabelText("Split mode"), {
    target: { value: "custom" },
  });
  await screen.findAllByRole("option", { name: "Central" });
  expect(screen.queryByLabelText("Member 1 share (AUD)")).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Your pickup"), {
    target: { value: "1" },
  });
  fireEvent.change(screen.getByLabelText("Your drop-off"), {
    target: { value: "2" },
  });
  await screen.findByText("Your distance: 5.52 km");
  fireEvent.click(screen.getByRole("button", { name: "Save expense" }));
  await waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(1));
  const [path, options] = vi.mocked(apiFetch).mock.calls[0];
  expect(path).toBe("/groups/7/carpool/entries");
  expect(JSON.parse(String(options?.body))).toMatchObject({
    amountCents: 1001,
    pickupLocationId: 1,
    dropoffLocationId: 2,
  });
  expect(createExpense).not.toHaveBeenCalled();
  expect(listCarpoolTrips).not.toHaveBeenCalled();
  expect(screen.queryByRole("combobox", { name: "Trip" })).not.toBeInTheDocument();
});

test("member loading can be retried", async () => {
  vi.mocked(listGroupMembers).mockRejectedValueOnce(new Error("offline"));
  render(<RecordExpenseDialog groupId={7} onClose={vi.fn()} onSaved={vi.fn()} />);
  fireEvent.click(await screen.findByText("Retry"));
  expect(await screen.findByLabelText("Payer")).toBeInTheDocument();
});

test("failed save retains input and does not report success", async () => {
  vi.mocked(createExpense).mockRejectedValueOnce(new Error("offline"));
  const { onSaved } = await form();
  fireEvent.click(screen.getByText("Save expense"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not confirm");
  expect(screen.getByLabelText("Description")).toHaveValue("Dinner");
  expect(onSaved).not.toHaveBeenCalled();
});

test("pending submission cannot be sent twice and stale completion is ignored", async () => {
  let finish: (value: { id: number }) => void = () => {};
  vi.mocked(createExpense).mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const { unmount, onSaved } = await form();
  fireEvent.click(screen.getByText("Save expense"));
  fireEvent.click(screen.getByText("Saving…"));
  expect(createExpense).toHaveBeenCalledTimes(1);
  expect(screen.getByText("Cancel")).toBeDisabled();
  unmount();
  finish({ id: 9 });
  await Promise.resolve();
  expect(onSaved).not.toHaveBeenCalled();
});

test("missing date blocks recording", async () => {
  await form();
  fireEvent.change(screen.getByLabelText("Expense date"), {
    target: { value: "" },
  });
  const formElement = screen.getByRole("button", { name: "Save expense" }).closest("form");
  if (!formElement) throw new Error("Form missing");
  fireEvent.submit(formElement);
  expect(createExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("valid expense date");
});

test("future dates cannot bypass the calendar limit", async () => {
  await form();
  const input = screen.getByLabelText("Expense date");
  expect(input).toHaveAttribute("max");
  fireEvent.change(input, { target: { value: "9999-12-31" } });
  const element = screen.getByRole("button", { name: "Save expense" }).closest("form");
  if (!element) throw new Error("Form missing");
  fireEvent.submit(element);
  expect(createExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("cannot be in the future");
});
