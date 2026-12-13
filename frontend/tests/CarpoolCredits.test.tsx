import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import * as api from "../src/api/carpoolExpenses";
import { CarpoolCredits } from "../src/features/carpool/CarpoolCredits";

vi.mock("../src/api/carpoolExpenses");
vi.mock("../src/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({ userId: "1" }),
}));
beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);

it("shows paid, share and signed credits including zero", async () => {
  vi.mocked(api.listCarpoolCredits).mockResolvedValue({
    groupId: 7,
    members: [
      {
        userId: 1,
        name: "Joy",
        paidCents: 3000,
        shareCents: 3500,
        creditCents: -500,
      },
      {
        userId: 2,
        name: "Sam",
        paidCents: 3200,
        shareCents: 2100,
        creditCents: 1100,
      },
      { userId: 3, name: "Alex", paidCents: 0, shareCents: 0, creditCents: 0 },
    ],
  });
  render(<CarpoolCredits groupId={7} />);
  const joy = await screen.findByRole("row", { name: /Joy/ });
  expect(within(joy).getByText("−AUD 5.00")).toBeInTheDocument();
  expect(within(joy).getByText("Owes")).toBeInTheDocument();
  expect(screen.getByText("Is owed")).toBeInTheDocument();
  expect(screen.getByText("Settled")).toBeInTheDocument();
});

it("ignores a late previous-group credit response and retries failures", async () => {
  let finish!: (value: {
    groupId: number;
    members: api.CarpoolCredit[];
  }) => void;
  vi.mocked(api.listCarpoolCredits).mockReturnValueOnce(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const view = render(<CarpoolCredits groupId={7} />);
  vi.mocked(api.listCarpoolCredits).mockRejectedValueOnce(new Error("offline"));
  view.rerender(<CarpoolCredits groupId={8} />);
  await screen.findByRole("alert");
  finish({
    groupId: 7,
    members: [
      {
        userId: 1,
        name: "Old member",
        paidCents: 0,
        shareCents: 0,
        creditCents: 0,
      },
    ],
  });
  vi.mocked(api.listCarpoolCredits).mockResolvedValue({
    groupId: 8,
    members: [],
  });
  await userEvent.click(screen.getByRole("button", { name: "Retry credits" }));
  await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  expect(screen.queryByText("Old member")).not.toBeInTheDocument();
});
