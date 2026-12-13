import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { editExpense } from "../src/api/editExpense";
import type { Expense } from "../src/api/expenses";
import { listMembers } from "../src/api/groups";
import { EditStoredExpenseDialog } from "../src/features/splitmate/expense-actions/EditStoredExpenseDialog";

vi.mock("../src/api/editExpense", () => ({ editExpense: vi.fn() }));
vi.mock("../src/api/groups", () => ({ listMembers: vi.fn() }));
const expense: Expense = {
  id: 42,
  groupId: 7,
  description: "Dinner",
  amountCents: 1000,
  payerId: 12,
  payerName: "Alice",
  createdAt: "2026-10-12T00:00:00Z",
  splits: [
    { userId: 12, userName: "Alice", shareCents: 700 },
    { userId: 18, userName: "Bob", shareCents: 300 },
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
  vi.mocked(listMembers).mockResolvedValue([
    { user_id: 12, name: "Alice" },
    { user_id: 18, name: "Bob" },
    { user_id: 24, name: "Joy" },
  ]);
  vi.mocked(editExpense).mockResolvedValue(undefined);
});
afterEach(cleanup);
async function open() {
  const saved = vi.fn();
  const cancel = vi.fn();
  render(<EditStoredExpenseDialog expense={expense} onCancel={cancel} onSaved={saved} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "Save changes" })).toBeEnabled());
  return { saved, cancel };
}
it("preserves custom shares when editing description and payer", async () => {
  const { saved } = await open();
  fireEvent.change(screen.getByLabelText("Description"), {
    target: { value: " Updated " },
  });
  fireEvent.change(screen.getByLabelText("Payer"), { target: { value: "24" } });
  fireEvent.click(screen.getByText("Save changes"));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  expect(editExpense).toHaveBeenCalledWith(7, 42, {
    expenseDate: "2026-10-12",
    description: "Updated",
    amountCents: 1000,
    payerId: 24,
    splits: [
      { userId: 12, shareCents: 700 },
      { userId: 18, shareCents: 300 },
    ],
  });
});
it("requires explicit redistribution after changing amount and allocates remainder cents", async () => {
  await open();
  fireEvent.change(screen.getByLabelText("Amount (AUD)"), {
    target: { value: "10.01" },
  });
  fireEvent.click(screen.getByText("Save changes"));
  expect(editExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("add up exactly");
  fireEvent.click(screen.getByText("Split equally"));
  expect(screen.getByLabelText("Share for Alice")).toHaveValue("5.01");
  expect(screen.getByLabelText("Share for Bob")).toHaveValue("5.00");
  fireEvent.click(screen.getByText("Save changes"));
  await waitFor(() => expect(editExpense).toHaveBeenCalledOnce());
});
it("changes participants and sends no display-only fields", async () => {
  await open();
  fireEvent.click(screen.getByRole("checkbox", { name: "Alice" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Joy" }));
  fireEvent.click(screen.getByText("Split equally"));
  fireEvent.click(screen.getByText("Save changes"));
  await waitFor(() => expect(editExpense).toHaveBeenCalledOnce());
  expect(vi.mocked(editExpense).mock.calls[0][2].splits).toEqual([
    { userId: 18, shareCents: 500 },
    { userId: 24, shareCents: 500 },
  ]);
});
it("cancel never calls PUT", async () => {
  const { cancel } = await open();
  fireEvent.click(screen.getByText("Cancel"));
  expect(cancel).toHaveBeenCalledOnce();
  expect(editExpense).not.toHaveBeenCalled();
});
it("retains input and permits retry after a failure", async () => {
  vi.mocked(editExpense).mockRejectedValueOnce(new Error("offline"));
  const { saved } = await open();
  fireEvent.change(screen.getByLabelText("Description"), {
    target: { value: "Keep me" },
  });
  fireEvent.click(screen.getByText("Save changes"));
  await screen.findByRole("alert");
  expect(screen.getByLabelText("Description")).toHaveValue("Keep me");
  expect(saved).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Save changes"));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
});
it("does not save while members fail to load", async () => {
  vi.mocked(listMembers).mockRejectedValueOnce(new Error("offline"));
  render(<EditStoredExpenseDialog expense={expense} onCancel={vi.fn()} onSaved={vi.fn()} />);
  await screen.findByText("Retry members");
  expect(screen.getByText("Save changes")).toBeDisabled();
  fireEvent.click(screen.getByText("Retry members"));
  await waitFor(() => expect(screen.getByText("Save changes")).toBeEnabled());
});
it("ignores a completed save after unmount", async () => {
  let finish = () => {};
  vi.mocked(editExpense).mockReturnValue(
    new Promise<void>((resolve) => {
      finish = resolve;
    }),
  );
  const { saved } = await open();
  fireEvent.click(screen.getByText("Save changes"));
  cleanup();
  finish();
  await Promise.resolve();
  expect(saved).not.toHaveBeenCalled();
});

it("requires explicit removal of a former participant before saving", async () => {
  vi.mocked(listMembers).mockResolvedValue([{ user_id: 12, name: "Alice" }]);
  render(<EditStoredExpenseDialog expense={expense} onCancel={vi.fn()} onSaved={vi.fn()} />);
  await screen.findByRole("button", { name: "Remove participant 18" });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(editExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("current group members");
  fireEvent.click(screen.getByRole("button", { name: "Remove participant 18" }));
  fireEvent.change(screen.getByLabelText("Share for Alice"), {
    target: { value: "10.00" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() =>
    expect(editExpense).toHaveBeenCalledWith(7, 42, {
      expenseDate: "2026-10-12",
      description: "Dinner",
      amountCents: 1000,
      payerId: 12,
      splits: [{ userId: 12, shareCents: 1000 }],
    }),
  );
});

it("edits a calendar date without changing existing shares", async () => {
  await open();
  fireEvent.change(screen.getByLabelText("Expense date"), { target: { value: "2024-02-29" } });
  fireEvent.click(screen.getByText("Save changes"));
  await waitFor(() => expect(editExpense).toHaveBeenCalledOnce());
  expect(vi.mocked(editExpense).mock.calls[0][2].expenseDate).toBe("2024-02-29");
  expect(vi.mocked(editExpense).mock.calls[0][2].splits).toEqual([
    { userId: 12, shareCents: 700 },
    { userId: 18, shareCents: 300 },
  ]);
});

it("blocks saving a future expense date", async () => {
  await open();
  const input = screen.getByLabelText("Expense date");
  expect(input).toHaveAttribute("max");
  fireEvent.change(input, { target: { value: "9999-12-31" } });
  fireEvent.click(screen.getByText("Save changes"));
  expect(editExpense).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("cannot be in the future");
});
