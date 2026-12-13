import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { DeleteExpenseDialog } from "../src/features/splitmate/expense-actions/DeleteExpenseDialog";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute("open");
  };
});
afterEach(cleanup);

const expense = Object.freeze({
  id: 42,
  groupId: 7,
  description: "Dinner",
  amountCents: 1000,
  payerId: 12,
});
const base = { expense, contextKey: "user-12", onCancel: vi.fn() };
function deferred() {
  let resolve = () => {};
  const promise = new Promise<void>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

describe("delete expense", () => {
  it("identifies the expense and supports Escape without a request", () => {
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    render(
      <DeleteExpenseDialog
        {...base}
        onCancel={onCancel}
        onConfirm={onConfirm}
        onDeleted={vi.fn()}
      />,
    );
    expect(screen.getByRole("dialog")).toHaveTextContent("AUD 10.00");
    expect(screen.getByRole("dialog")).toHaveTextContent("Dinner");
    expect(screen.getByText("Cancel")).toHaveFocus();
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(onCancel).toHaveBeenCalledOnce();
    expect(onConfirm).not.toHaveBeenCalled();
  });
  it("guards repeated requests, cancellation and premature success", async () => {
    const job = deferred();
    const onConfirm = vi.fn(() => job.promise);
    const onDeleted = vi.fn();
    const onCancel = vi.fn();
    render(
      <DeleteExpenseDialog
        {...base}
        onCancel={onCancel}
        onConfirm={onConfirm}
        onDeleted={onDeleted}
      />,
    );
    const button = screen.getByText("Delete expense");
    fireEvent.click(button);
    fireEvent.click(button);
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(onConfirm).toHaveBeenCalledOnce();
    expect(onCancel).not.toHaveBeenCalled();
    expect(screen.getByText("Cancel")).toBeDisabled();
    expect(onDeleted).not.toHaveBeenCalled();
    await act(async () => job.resolve());
    expect(onDeleted).toHaveBeenCalledOnce();
  });
  it("allows retry after failure", async () => {
    const onConfirm = vi
      .fn()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(undefined);
    const onDeleted = vi.fn();
    render(<DeleteExpenseDialog {...base} onConfirm={onConfirm} onDeleted={onDeleted} />);
    await userEvent.click(screen.getByText("Delete expense"));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(onDeleted).not.toHaveBeenCalled();
    await userEvent.click(screen.getByText("Try again"));
    expect(onDeleted).toHaveBeenCalledOnce();
  });
  it("does not update the host after unmounting", async () => {
    const job = deferred();
    const onDeleted = vi.fn();
    const { unmount } = render(
      <DeleteExpenseDialog {...base} onConfirm={() => job.promise} onDeleted={onDeleted} />,
    );
    fireEvent.click(screen.getByText("Delete expense"));
    unmount();
    await act(async () => job.resolve());
    expect(onDeleted).not.toHaveBeenCalled();
  });
});
