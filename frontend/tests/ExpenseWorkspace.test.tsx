import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createGroup, deleteGroup, listGroupMembers, listGroups } from "../src/api/groups";
import { listUsers } from "../src/api/users";
import { ExpenseWorkspace } from "../src/features/splitmate/ExpenseWorkspace";
import { setCurrentUserId } from "../src/hooks/useCurrentUser";
vi.mock("../src/api/groups", () => ({
  listGroups: vi.fn(),
  listGroupMembers: vi.fn(),
  createGroup: vi.fn(),
  addGroupMember: vi.fn(),
  removeGroupMember: vi.fn(),
  deleteGroup: vi.fn(),
}));
vi.mock("../src/api/users", () => ({ listUsers: vi.fn() }));
vi.mock("../src/components/UserSwitcher", () => ({ UserSwitcher: () => null }));
vi.mock("../src/features/splitmate/DeletableExpenseHistory", () => ({
  DeletableExpenseHistory: ({ groupId }: { groupId: number | null }) => (
    <output>History: {groupId ?? "none"}</output>
  ),
}));
const group = { id: 7, name: "Trip", created_by: 12, created_at: "2026-10-13" };
beforeEach(() => {
  vi.resetAllMocks();
  setCurrentUserId("12");
  vi.mocked(listGroups).mockResolvedValue([group]);
  vi.mocked(listGroupMembers).mockResolvedValue([]);
  vi.mocked(listUsers).mockResolvedValue([{ id: 12, name: "Alice", email: "a@test" }]);
  vi.spyOn(window, "confirm").mockReturnValue(true);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
it("passes sidebar selection to editable history", async () => {
  vi.mocked(listGroups).mockResolvedValue([group, { ...group, id: 8, name: "Weekend" }]);
  render(<ExpenseWorkspace />);
  fireEvent.click((await screen.findAllByRole("button", { name: "Open group" }))[0]);
  await screen.findByText("History: 7");
  fireEvent.click(screen.getByRole("button", { name: "Weekend" }));
  expect(screen.getByText("History: 8")).toBeInTheDocument();
});
it("clears old groups and history on user change", async () => {
  render(<ExpenseWorkspace />);
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  await screen.findByText("History: 7");
  vi.mocked(listGroups).mockResolvedValue([]);
  act(() => setCurrentUserId("18"));
  await screen.findByText("No groups yet.");
  expect(screen.queryByText("History: 7")).not.toBeInTheDocument();
});
it("creates and selects a group", async () => {
  vi.mocked(createGroup).mockResolvedValue({
    ...group,
    id: 9,
    name: "New trip",
  });
  render(<ExpenseWorkspace />);
  await screen.findByRole("button", { name: "Open group" });
  fireEvent.click(screen.getByRole("button", { name: "Create a group" }));
  fireEvent.change(screen.getByLabelText("Group name"), {
    target: { value: "New trip" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Create group" }));
  await screen.findByText("History: 9");
  expect(createGroup).toHaveBeenCalledWith("New trip");
});
it("clears history after deleting selected group", async () => {
  vi.mocked(deleteGroup).mockResolvedValue(undefined);
  render(<ExpenseWorkspace />);
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  await screen.findByText("History: 7");
  fireEvent.click(screen.getByRole("button", { name: "Delete group Trip" }));
  await screen.findByText("No groups yet.");
  expect(deleteGroup).toHaveBeenCalledWith(7);
});
it("retries failed loading", async () => {
  vi.mocked(listGroups).mockRejectedValueOnce(new Error("Offline"));
  render(<ExpenseWorkspace />);
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Retry groups" }));
  fireEvent.click(await screen.findByRole("button", { name: "Open group" }));
  await screen.findByText("History: 7");
});
