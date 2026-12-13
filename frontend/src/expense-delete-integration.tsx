import { useState } from "react";
import { createRoot } from "react-dom/client";
import { SplitMate } from "./features/splitmate/SplitMate";
import { setCurrentUserId } from "./hooks/useCurrentUser";

function IntegrationCheck() {
  const [group, setGroup] = useState("1");
  const [user, setUser] = useState("1");
  const [selected, setSelected] = useState<number | null>(null);
  return (
    <>
      <form
        style={{ padding: 20, background: "#fff5d6" }}
        onSubmit={(event) => {
          event.preventDefault();
          const groupId = Number(group);
          const userId = Number(user);
          if (
            !Number.isSafeInteger(groupId) ||
            groupId <= 0 ||
            !Number.isSafeInteger(userId) ||
            userId <= 0
          )
            return;
          setCurrentUserId(String(userId));
          setSelected(groupId);
        }}
      >
        <p>
          <strong>Development integration check — real API, real deletion.</strong> Use only a
          dedicated development group. This page is not the mock preview.
        </p>
        <label>
          Group ID{" "}
          <input
            required
            type="number"
            min="1"
            step="1"
            value={group}
            onChange={(event) => setGroup(event.target.value)}
          />
        </label>{" "}
        <label>
          User ID{" "}
          <input
            required
            type="number"
            min="1"
            step="1"
            value={user}
            onChange={(event) => setUser(event.target.value)}
          />
        </label>{" "}
        <button type="submit">Load group</button>
      </form>
      <SplitMate selectedGroupId={selected} />
    </>
  );
}

const root = document.getElementById("root");
if (root && import.meta.env.DEV) createRoot(root).render(<IntegrationCheck />);
