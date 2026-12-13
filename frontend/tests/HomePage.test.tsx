import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HomePage } from "../src/features/splitmate/HomePage";

describe("HomePage", () => {
  it("shows the workspace groups and opens group creation or a selected group", () => {
    const onCreateGroup = vi.fn();
    const onOpenGroup = vi.fn();
    const groups = [{ id: 7, name: "Sydney apartment", created_by: 1, created_at: "2026-10-01" }];

    render(
      <HomePage
        groups={groups}
        loadingGroups={false}
        onCreateGroup={onCreateGroup}
        onOpenGroup={onOpenGroup}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Shared moments. Simple splits." }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "My groups" })).toBeInTheDocument();
    expect(screen.getByText("Sydney apartment")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Open group/ }));
    expect(onOpenGroup).toHaveBeenCalledWith(7);

    fireEvent.click(screen.getByRole("button", { name: "Create a group" }));

    expect(onCreateGroup).toHaveBeenCalledOnce();
  });
});
