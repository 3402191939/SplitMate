import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type Expense, listExpenses } from "../src/api/expenses";
import { loadFairnessReport } from "../src/api/fairnessReport";
import { listGroupMembers, listGroups } from "../src/api/groups";
import { listUsers } from "../src/api/users";
import { SplitMate } from "../src/features/splitmate/SplitMate";
import { balanceAmount, calculateBalances } from "../src/features/splitmate/balances";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";

vi.mock("../src/api/expenses", () => ({ listExpenses: vi.fn() }));
vi.mock("../src/api/fairnessReport");
vi.mock("../src/api/groups", () => ({
  listGroups: vi.fn(),
  listGroupMembers: vi.fn(),
  createGroup: vi.fn(),
  addGroupMember: vi.fn(),
  deleteGroup: vi.fn(),
  removeGroupMember: vi.fn(),
}));
vi.mock("../src/api/users", () => ({ listUsers: vi.fn() }));
vi.mock("../src/features/splitmate/record-expense/RecordExpenseDialog", () => ({
  RecordExpenseDialog: ({ onSaved }: { onSaved: () => void }) => (
    <button type="button" onClick={onSaved}>
      Save new expense
    </button>
  ),
}));
vi.mock("../src/features/splitmate/expense-actions/EditStoredExpenseDialog", () => ({
  EditStoredExpenseDialog: ({ onSaved }: { onSaved: () => void }) => (
    <button type="button" onClick={onSaved}>
      Save edited expense
    </button>
  ),
}));
vi.mock("../src/features/splitmate/expense-actions/DeleteExpenseDialog", () => ({
  DeleteExpenseDialog: ({ onDeleted }: { onDeleted: () => void }) => (
    <button type="button" onClick={onDeleted}>
      Confirm deletion
    </button>
  ),
}));

const expense: Expense = {
  id: 1,
  groupId: 7,
  description: "Dinner",
  amountCents: 1001,
  payerId: 1,
  payerName: "Alice",
  createdAt: "",
  splits: [
    { userId: 1, userName: "Alice", shareCents: 501 },
    { userId: 2, userName: "Bob", shareCents: 500 },
  ],
};
const users = [
  { id: 1, name: "Alice", email: "a@test" },
  { id: 2, name: "Bob", email: "b@test" },
];
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(loadFairnessReport).mockResolvedValue({
    groupId: 7,
    startDate: null,
    endDate: null,
    tripCount: 0,
    totalPaidCents: 0,
    totalDistanceMeters: 0,
    members: [],
  });
  setCurrentUserId("1");
  vi.mocked(listUsers).mockResolvedValue(users);
  vi.mocked(listGroups).mockResolvedValue([
    { id: 7, name: "Trip", created_by: 1, created_at: "" },
    { id: 8, name: "Apartment", created_by: 1, created_at: "" },
  ]);
  vi.mocked(listGroupMembers).mockResolvedValue(
    users.map((user) => ({
      id: user.id,
      user_id: user.id,
      name: user.name,
      email: user.email,
      group_id: 7,
      created_at: "",
    })),
  );
  vi.mocked(listExpenses).mockResolvedValue([expense]);
});
function summary() {
  return within(screen.getByRole("region", { name: "Group summary" }));
}

test("fairness report and personal balances coexist while switching tabs", async () => {
  render(<SplitMate selectedGroupId={7} />);
  await waitFor(() => expect(summary().getByText("AUD 5.00")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "Report" }));
  await screen.findByText("No carpool trips in this date range.");
  expect(summary().getByText("AUD 5.00")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Expenses" }));
  expect(screen.getByRole("button", { name: "Edit Dinner" })).toBeVisible();
  expect(summary().getByText("AUD 5.00")).toBeInTheDocument();
});

test("saved cents balance exactly, including former members and negative sub-dollar balances", () => {
  const result = calculateBalances([
    expense,
    {
      ...expense,
      id: 2,
      payerId: 2,
      payerName: "Bob",
      amountCents: 303,
      splits: [
        { userId: 1, userName: "Alice", shareCents: 101 },
        { userId: 3, userName: "Former member", shareCents: 202 },
      ],
    },
  ]);
  expect(result.totalCents).toBe(1304);
  expect(result.members.get(1)?.netCents).toBe(399);
  expect(result.members.get(2)?.netCents).toBe(-197);
  expect([...result.members.values()].reduce((sum, member) => sum + member.netCents, 0)).toBe(0);
  expect(balanceAmount(-1)).toBe("−AUD 0.01");
  expect(calculateBalances([]).totalCents).toBe(0);
});

test("summary cards refresh after recording, editing and deleting", async () => {
  vi.mocked(listExpenses).mockResolvedValueOnce([]).mockResolvedValue([expense]);
  render(<SplitMate selectedGroupId={7} />);
  await waitFor(() => expect(summary().getAllByText("AUD 0.00")).toHaveLength(3));
  fireEvent.click(screen.getByRole("button", { name: "add" }));
  fireEvent.click(screen.getByText("Save new expense"));
  await waitFor(() => expect(summary().getByText("AUD 5.00")).toBeInTheDocument());
  expect(summary().getAllByText("AUD 10.01")).toHaveLength(2);
  vi.mocked(listExpenses).mockResolvedValue([
    {
      ...expense,
      amountCents: 2000,
      splits: [
        { userId: 1, userName: "Alice", shareCents: 300 },
        { userId: 2, userName: "Bob", shareCents: 1700 },
      ],
    },
  ]);
  fireEvent.click(screen.getByRole("button", { name: "Edit Dinner" }));
  fireEvent.click(screen.getByText("Save edited expense"));
  await waitFor(() => expect(summary().getByText("AUD 17.00")).toBeInTheDocument());
  vi.mocked(listExpenses).mockResolvedValue([]);
  fireEvent.click(screen.getByRole("button", { name: "Delete Dinner" }));
  fireEvent.click(screen.getByText("Confirm deletion"));
  await waitFor(() => expect(summary().getAllByText("AUD 0.00")).toHaveLength(3));
});

test("switching users recalculates personal totals", async () => {
  render(<SplitMate selectedGroupId={7} />);
  await waitFor(() => expect(summary().getByText("AUD 5.00")).toBeInTheDocument());
  await act(async () => setCurrentUserId("2"));
  await waitFor(() => expect(summary().getByText("−AUD 5.00")).toBeInTheDocument());
  expect(summary().getByText("AUD 0.00")).toBeInTheDocument();
  expect(summary().getByText("You owe")).toBeInTheDocument();
});

test("late previous-group response cannot populate selected group's balances", async () => {
  let resolveOld: (items: Expense[]) => void = () => {};
  vi.mocked(listExpenses).mockImplementation((id) =>
    id === 7
      ? new Promise((resolve) => {
          resolveOld = resolve;
        })
      : Promise.resolve([]),
  );
  render(<SplitMate selectedGroupId={7} />);
  await waitFor(() => expect(listExpenses).toHaveBeenCalledWith(7));
  fireEvent.click(screen.getByRole("button", { name: "Apartment" }));
  await waitFor(() => expect(summary().getAllByText("AUD 0.00")).toHaveLength(3));
  await act(async () => resolveOld([expense]));
  expect(summary().getAllByText("AUD 0.00")).toHaveLength(3);
});

test("failed refresh hides old totals until successful retry", async () => {
  render(<SplitMate selectedGroupId={7} />);
  await waitFor(() => expect(summary().getByText("AUD 5.00")).toBeInTheDocument());
  vi.mocked(listExpenses).mockRejectedValueOnce(new Error("offline"));
  fireEvent.click(screen.getByRole("button", { name: "Edit Dinner" }));
  fireEvent.click(screen.getByText("Save edited expense"));
  await waitFor(() => expect(summary().getAllByText("Unavailable")).toHaveLength(3));
  expect(summary().queryByText("AUD 5.00")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry refresh" }));
  await waitFor(() => expect(summary().getByText("AUD 5.00")).toBeInTheDocument());
});
