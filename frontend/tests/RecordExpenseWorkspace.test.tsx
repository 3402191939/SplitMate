import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { listExpenses } from "../src/api/expenses";
import { loadFairnessReport } from "../src/api/fairnessReport";
import { listGroupMembers, listGroups } from "../src/api/groups";
import { listUsers } from "../src/api/users";
import { SplitMate } from "../src/features/splitmate/SplitMate";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";

vi.mock("../src/api/groups", () => ({
  listGroups: vi.fn(),
  listGroupMembers: vi.fn(),
  createGroup: vi.fn(),
  addGroupMember: vi.fn(),
  deleteGroup: vi.fn(),
  removeGroupMember: vi.fn(),
}));
vi.mock("../src/api/users", () => ({ listUsers: vi.fn() }));
vi.mock("../src/api/expenses", () => ({ listExpenses: vi.fn() }));
vi.mock("../src/api/fairnessReport");
vi.mock("../src/features/splitmate/DeletableExpenseHistory", () => ({
  DeletableExpenseHistory: ({ groupId, refreshKey }: { groupId: number; refreshKey: number }) => (
    <output data-testid="history">
      {groupId}:{refreshKey}
    </output>
  ),
}));
vi.mock("../src/features/splitmate/record-expense/RecordExpenseDialog", () => ({
  RecordExpenseDialog: ({ onSaved }: { onSaved: () => void }) => (
    <button onClick={onSaved} type="button">
      Confirm record
    </button>
  ),
}));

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
  vi.mocked(listExpenses).mockResolvedValue([]);
  setCurrentUserId("1");
  vi.mocked(listUsers).mockResolvedValue([{ id: 1, name: "Owner", email: "owner@example.com" }]);
  vi.mocked(listGroups).mockResolvedValue([{ id: 7, name: "Trip", created_by: 1, created_at: "" }]);
  vi.mocked(listGroupMembers).mockResolvedValue([
    { id: 1, user_id: 1, group_id: 7, name: "Owner", email: "", created_at: "" },
  ]);
});

test("Report switches to fairness data and reopens with fresh report data", async () => {
  render(<SplitMate />);
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  fireEvent.click(screen.getByRole("button", { name: "Report" }));
  await screen.findByText("No carpool trips in this date range.");
  expect(screen.getByTestId("history")).not.toBeVisible();
  const initialCalls = vi.mocked(loadFairnessReport).mock.calls.length;
  fireEvent.click(screen.getByRole("button", { name: "Expenses" }));
  expect(screen.getByTestId("history")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Report" }));
  await screen.findByText("No carpool trips in this date range.");
  expect(loadFairnessReport).toHaveBeenCalledTimes(initialCalls + 1);
});

test("Add expense opens form and successful creation refreshes selected history", async () => {
  render(<SplitMate />);
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  const add = await screen.findByRole("button", { name: "add" });
  await waitFor(() => expect(add).toBeEnabled());
  fireEvent.click(add);
  fireEvent.click(screen.getByText("Confirm record"));
  expect(screen.queryByText("Confirm record")).not.toBeInTheDocument();
  expect(screen.getByTestId("history")).toHaveTextContent("7:1");
});

test("changing identity closes old form and clears the previous group", async () => {
  render(<SplitMate />);
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  const add = await screen.findByRole("button", { name: "add" });
  await waitFor(() => expect(add).toBeEnabled());
  fireEvent.click(add);
  vi.mocked(listGroups).mockResolvedValue([]);
  await act(async () => {
    setCurrentUserId("2");
  });
  await screen.findByText("No groups yet.");
  expect(screen.queryByText("Confirm record")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "add" })).not.toBeInTheDocument();
});
