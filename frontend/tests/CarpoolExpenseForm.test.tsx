import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import {
  type CarpoolTrip,
  listCarpoolTrips,
  listLocations,
  previewRoute,
} from "../src/api/carpool";
import { ApiError, apiFetch } from "../src/api/client";
import { listExpenses } from "../src/api/expenses";
import { listGroupMembers } from "../src/api/groups";
import { listUsers } from "../src/api/users";
import { CarpoolExpenseDialog } from "../src/features/carpool/CarpoolExpenseForm";
import { DeletableExpenseHistory } from "../src/features/splitmate/DeletableExpenseHistory";

const actor = vi.hoisted(() => ({ id: "1" }));
vi.mock("../src/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({ userId: actor.id }),
}));
vi.mock("../src/api/carpool");
vi.mock("../src/api/groups");
vi.mock("../src/api/users");
vi.mock("../src/api/expenses");
vi.mock("../src/api/client", async (original) => ({
  ...(await original<object>()),
  apiFetch: vi.fn(),
}));

const trip: CarpoolTrip = {
  id: 41,
  groupId: 7,
  tripDate: "2026-10-28",
  description: "Station pickup",
  locked: true,
  passengers: [
    {
      userId: 1,
      userName: "Joy",
      pickupLocationId: 1,
      dropoffLocationId: 3,
      distanceMeters: 10000,
    },
  ],
};
const expense = {
  id: 9,
  tripId: 41,
  groupId: 7,
  description: "Petrol",
  amountCents: 1600,
  payerId: 1,
  payerName: "Joy",
  expenseDate: "2026-10-28",
  createdAt: "",
  splits: [],
};

beforeEach(() => {
  vi.resetAllMocks();
  actor.id = "1";
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  vi.mocked(listLocations).mockResolvedValue([
    { id: 1, name: "A" },
    { id: 2, name: "B" },
    { id: 3, name: "C" },
  ]);
  vi.mocked(listCarpoolTrips).mockResolvedValue([trip]);
  vi.mocked(listGroupMembers).mockResolvedValue(
    [1, 2].map((id) => ({
      id,
      user_id: id,
      group_id: 7,
      name: id === 1 ? "Joy" : "Sam",
      email: "",
      created_at: "",
    })),
  );
  vi.mocked(listUsers).mockResolvedValue([]);
  vi.mocked(previewRoute).mockResolvedValue({
    stops: [],
    segments: [],
    totalDistanceMeters: 6000,
  });
  vi.mocked(apiFetch).mockResolvedValue({ id: 9, tripId: 41 });
});

test("prefills only the current passenger's saved stops in Custom mode", async () => {
  render(<CarpoolExpenseDialog expense={expense} onCancel={vi.fn()} onSaved={vi.fn()} />);
  await waitFor(() => expect(screen.getByLabelText("Your pickup")).toHaveValue("1"));
  expect(screen.getByLabelText("Your drop-off")).toHaveValue("3");
  expect(screen.getByLabelText("Split mode")).toHaveValue("custom");
  expect(screen.getByLabelText("Split mode")).toBeDisabled();
  expect(screen.queryByRole("combobox", { name: "Trip" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Description (title)")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("Amount (AUD)")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("Payer")).toBeDisabled();
  expect(screen.queryByRole("combobox", { name: "Passenger" })).not.toBeInTheDocument();
});

test("another page user can supplement the same trip through Edit", async () => {
  actor.id = "2";
  const saved = vi.fn();
  render(<CarpoolExpenseDialog expense={expense} onCancel={vi.fn()} onSaved={saved} />);
  await screen.findAllByRole("option", { name: "B" });
  expect(screen.getByLabelText("Your pickup")).toHaveValue("");
  expect(screen.getByText("Sam", { selector: "strong" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Your pickup"), {
    target: { value: "2" },
  });
  fireEvent.change(screen.getByLabelText("Your drop-off"), {
    target: { value: "3" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  const [path, options] = vi.mocked(apiFetch).mock.calls[0];
  expect(path).toBe("/groups/7/carpool/entries/9");
  const body = JSON.parse(String(options?.body));
  expect(body).toEqual({ pickupLocationId: 2, dropoffLocationId: 3 });
  expect(body).not.toHaveProperty("userId");
  expect(body).not.toHaveProperty("distanceMeters");
});

test("failed saves retain stops and do not close the edit dialog", async () => {
  vi.mocked(apiFetch).mockRejectedValue(new ApiError(503, "{}"));
  const saved = vi.fn();
  render(<CarpoolExpenseDialog expense={expense} onCancel={vi.fn()} onSaved={saved} />);
  await waitFor(() => expect(screen.getByLabelText("Your pickup")).toHaveValue("1"));
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Check expense history");
  expect(screen.getByLabelText("Your pickup")).toHaveValue("1");
  expect(saved).not.toHaveBeenCalled();
});

test("Edit on a linked history record opens the Custom carpool editor", async () => {
  vi.mocked(listExpenses).mockResolvedValue([expense]);
  render(<DeletableExpenseHistory groupId={7} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Petrol" }));
  expect(screen.getByRole("heading", { name: "Edit carpool expense" })).toBeInTheDocument();
  await waitFor(() => expect(screen.getByLabelText("Your pickup")).toHaveValue("1"));
  expect(screen.getByLabelText("Split mode")).toHaveValue("custom");
});

test("deleting a Custom record explains that its trip and passenger records are removed", async () => {
  vi.mocked(listExpenses).mockResolvedValue([expense]);
  render(<DeletableExpenseHistory groupId={7} />);
  fireEvent.click(await screen.findByRole("button", { name: "Delete Petrol" }));
  expect(
    screen.getByText("The trip and all passenger stops and mileage will also be deleted."),
  ).toBeInTheDocument();
});
