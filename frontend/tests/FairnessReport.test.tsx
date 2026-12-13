import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type FairnessReportData, loadFairnessReport } from "../src/api/fairnessReport";
import { FairnessReport } from "../src/features/carpool/FairnessReport";

vi.mock("../src/api/fairnessReport");
const actor = vi.hoisted(() => ({ id: "1" }));
vi.mock("../src/hooks/useCurrentUser", () => ({
  useCurrentUser: () => ({ userId: actor.id }),
}));
const data: FairnessReportData = {
  groupId: 7,
  startDate: null,
  endDate: null,
  tripCount: 1,
  totalDistanceMeters: 16000,
  totalPaidCents: 1600,
  members: [
    {
      userId: 1,
      name: "Joy",
      tripCount: 1,
      distanceMeters: 10000,
      paidCents: 1600,
      shareCents: 1000,
      creditCents: 600,
      isCurrentMember: true,
    },
    {
      userId: 2,
      name: "Sam",
      tripCount: 1,
      distanceMeters: 6000,
      paidCents: 0,
      shareCents: 600,
      creditCents: -600,
      isCurrentMember: false,
    },
  ],
};
beforeEach(() => {
  vi.resetAllMocks();
  actor.id = "1";
  vi.mocked(loadFairnessReport).mockResolvedValue(data);
});

test("shows persisted per-member mileage, payments, shares and signed credits", async () => {
  render(<FairnessReport groupId={7} />);
  const table = await screen.findByRole("table");
  const joy = within(table).getByRole("row", { name: /Joy/ });
  expect(joy).toHaveTextContent("AUD 16.00");
  expect(joy).toHaveTextContent("AUD 10.00");
  expect(joy).toHaveTextContent("AUD 6.00Is owed");
  const sam = within(table).getByRole("row", { name: /Sam/ });
  expect(sam).toHaveTextContent("−AUD 6.00");
  expect(sam).toHaveTextContent("Former member");
  expect(sam).toHaveTextContent("Owes");
});

test("date selection filters automatically, rejects reversed ranges and clearing resets it", async () => {
  render(<FairnessReport groupId={7} />);
  await screen.findByRole("table");
  expect(screen.queryByRole("button", { name: "Apply" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "All dates" })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("To"), {
    target: { value: "2026-10-28" },
  });
  await waitFor(() => expect(loadFairnessReport).toHaveBeenLastCalledWith(7, "", "2026-10-28"));
  const calls = vi.mocked(loadFairnessReport).mock.calls.length;
  fireEvent.change(screen.getByLabelText("From"), {
    target: { value: "2026-10-29" },
  });
  expect(screen.getByRole("alert")).toHaveTextContent("Start date");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(loadFairnessReport).toHaveBeenCalledTimes(calls);
  fireEvent.change(screen.getByLabelText("From"), {
    target: { value: "2026-10-28" },
  });
  await waitFor(() =>
    expect(loadFairnessReport).toHaveBeenLastCalledWith(7, "2026-10-28", "2026-10-28"),
  );
  fireEvent.change(screen.getByLabelText("From"), { target: { value: "" } });
  fireEvent.change(screen.getByLabelText("To"), { target: { value: "" } });
  await waitFor(() => expect(loadFairnessReport).toHaveBeenLastCalledWith(7, "", ""));
});

test("empty results have a clear message without a misleading zero table", async () => {
  vi.mocked(loadFairnessReport).mockResolvedValue({
    ...data,
    tripCount: 0,
    totalPaidCents: 0,
    totalDistanceMeters: 0,
    members: [],
  });
  render(<FairnessReport groupId={7} />);
  expect(await screen.findByText("No carpool trips in this date range.")).toBeInTheDocument();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});

test("failed loads hide totals and can be retried", async () => {
  vi.mocked(loadFairnessReport).mockRejectedValueOnce(new Error("offline"));
  render(<FairnessReport groupId={7} />);
  await screen.findByRole("alert");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Retry report" }));
  await screen.findByRole("table");
});

test("group and user changes clear old results and ignore stale requests", async () => {
  let finish: (value: FairnessReportData) => void = () => {};
  vi.mocked(loadFairnessReport).mockReturnValueOnce(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const view = render(<FairnessReport groupId={7} />);
  view.rerender(<FairnessReport groupId={8} />);
  await screen.findByRole("table");
  await act(async () => {
    finish({
      ...data,
      members: [{ ...data.members[0], name: "Stale person" }],
    });
  });
  expect(screen.queryByText("Stale person")).not.toBeInTheDocument();
  actor.id = "2";
  view.rerender(<FairnessReport groupId={8} />);
  await waitFor(() => expect(loadFairnessReport).toHaveBeenCalledTimes(3));
});

test("ledger changes refresh the same selected date range", async () => {
  const view = render(<FairnessReport groupId={7} refreshKey={0} />);
  await screen.findByRole("table");
  fireEvent.change(screen.getByLabelText("From"), {
    target: { value: "2026-10-28" },
  });
  await waitFor(() => expect(loadFairnessReport).toHaveBeenCalledTimes(2));
  view.rerender(<FairnessReport groupId={7} refreshKey={1} />);
  await waitFor(() => expect(loadFairnessReport).toHaveBeenLastCalledWith(7, "2026-10-28", ""));
  expect(loadFairnessReport).toHaveBeenCalledTimes(3);
});
