import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { deleteExpense } from "../src/api/deleteExpense";
import { editExpense } from "../src/api/editExpense";
import { type Expense, listExpenses } from "../src/api/expenses";
import { listMembers } from "../src/api/groups";
import { DeletableExpenseHistory } from "../src/features/splitmate/DeletableExpenseHistory";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";

vi.mock("../src/api/expenses", () => ({ listExpenses: vi.fn() }));
vi.mock("../src/api/deleteExpense", () => ({ deleteExpense: vi.fn() }));
vi.mock("../src/api/editExpense", () => ({ editExpense: vi.fn() }));
vi.mock("../src/api/groups", () => ({ listMembers: vi.fn() }));
const sample: Expense = {
  id: 42,
  description: "Dinner",
  amountCents: 1000,
  payerName: "Alice",
  groupId: 7,
  payerId: 12,
  createdAt: "2026-10-12T03:00:00Z",
  splits: [
    { userId: 12, userName: "Alice", shareCents: 500 },
    { userId: 18, userName: "Bob", shareCents: 500 },
  ],
};
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute("open");
  };
});
beforeEach(() => {
  vi.resetAllMocks();
  setCurrentUserId("12");
  vi.mocked(listExpenses).mockResolvedValue([sample]);
  vi.mocked(deleteExpense).mockResolvedValue(undefined);
});
afterEach(cleanup);
async function openDelete() {
  fireEvent.click(await screen.findByRole("button", { name: "Delete Dinner" }));
}

it("waits for selection and does not fetch a null group", () => {
  render(<DeletableExpenseHistory groupId={null} />);
  expect(listExpenses).not.toHaveBeenCalled();
});

it("cancels without sending a DELETE or changing the list", async () => {
  render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(deleteExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Delete Dinner" })).toBeInTheDocument();
});

it("deletes the selected group expense and refreshes the list", async () => {
  vi.mocked(listExpenses).mockResolvedValueOnce([sample]).mockResolvedValue([]);
  render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  fireEvent.click(screen.getByRole("button", { name: "Delete expense" }));
  await screen.findByText("No expenses recorded yet.");
  expect(deleteExpense).toHaveBeenCalledWith(7, 42);
  expect(listExpenses).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("heading", { name: "Group expenses" })).toHaveFocus();
});

it("keeps the expense on DELETE failure and retries", async () => {
  vi.mocked(deleteExpense).mockRejectedValueOnce(new Error("failed")).mockResolvedValue(undefined);
  render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  fireEvent.click(screen.getByRole("button", { name: "Delete expense" }));
  fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
  await waitFor(() => expect(deleteExpense).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
});

it("distinguishes refresh failure from successful deletion and retries only GET", async () => {
  vi.mocked(listExpenses)
    .mockResolvedValueOnce([sample])
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValue([]);
  render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  fireEvent.click(screen.getByRole("button", { name: "Delete expense" }));
  fireEvent.click(await screen.findByRole("button", { name: "Retry refresh" }));
  await screen.findByText("No expenses recorded yet.");
  expect(deleteExpense).toHaveBeenCalledTimes(1);
  expect(screen.getByText("Expense deleted.")).toBeInTheDocument();
});

it("does not display controls when the history API denies access", async () => {
  vi.mocked(listExpenses).mockRejectedValue(new ApiError(404, "Group not found"));
  render(<DeletableExpenseHistory groupId={7} />);
  await screen.findByRole("alert");
  expect(screen.queryByRole("button", { name: /Delete/ })).not.toBeInTheDocument();
});

it("closes old dialogs and refetches on a user change", async () => {
  render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  vi.mocked(listExpenses).mockResolvedValue([]);
  act(() => setCurrentUserId("18"));
  await screen.findByText("No expenses recorded yet.");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(listExpenses).toHaveBeenCalledTimes(2);
});

it("ignores a pending deletion completion after switching groups", async () => {
  let finish: () => void = () => {};
  vi.mocked(deleteExpense).mockReturnValue(
    new Promise<void>((resolve) => {
      finish = resolve;
    }),
  );
  const { rerender } = render(<DeletableExpenseHistory groupId={7} />);
  await openDelete();
  fireEvent.click(screen.getByRole("button", { name: "Delete expense" }));
  vi.mocked(listExpenses).mockResolvedValue([{ ...sample, id: 90, description: "Other group" }]);
  rerender(<DeletableExpenseHistory groupId={8} />);
  await screen.findByRole("button", { name: "Delete Other group" });
  await act(async () => finish());
  expect(screen.getByRole("button", { name: "Delete Other group" })).toBeInTheDocument();
  expect(screen.queryByText("Expense deleted.")).not.toBeInTheDocument();
  expect(listExpenses).toHaveBeenCalledTimes(2);
});

it("saves a real-contract edit and reloads history", async () => {
  vi.mocked(listMembers).mockResolvedValue([
    { user_id: 12, name: "Alice" },
    { user_id: 18, name: "Bob" },
  ]);
  vi.mocked(editExpense).mockResolvedValue(undefined);
  render(<DeletableExpenseHistory groupId={7} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Dinner" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save changes" })).toBeEnabled());
  fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Lunch" } });
  vi.mocked(listExpenses).mockResolvedValue([{ ...sample, description: "Lunch" }]);
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await screen.findByRole("button", { name: "Edit Lunch" });
  expect(screen.getByText("Expense updated.")).toBeInTheDocument();
  expect(editExpense).toHaveBeenCalledOnce();
  expect(listExpenses).toHaveBeenCalledTimes(2);
});

it("shows the expense date instead of inline split details", async () => {
  vi.mocked(listExpenses).mockResolvedValue([{ ...sample, expenseDate: "2024-02-29" }]);
  render(<DeletableExpenseHistory groupId={7} />);
  const date = await screen.findByText("29/02/2024");
  expect(date.tagName).toBe("TIME");
  expect(date).toHaveAttribute("datetime", "2024-02-29");
  expect(screen.queryByText(/Split between/)).not.toBeInTheDocument();
});
