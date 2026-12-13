import { useEffect, useState } from "react";
import { type User, listUsers } from "../api/users";
import { useCurrentUser } from "../hooks/useCurrentUser";

export function UserSwitcher() {
  const [users, setUsers] = useState<User[]>([]);
  const { userId, setUserId } = useCurrentUser();

  // This effect must run only once on mount, using whatever userId/setUserId
  // are current then, to seed the default user the first time none is
  // stored -- it must not re-run every time userId changes.
  // biome-ignore lint/correctness/useExhaustiveDependencies: intentionally run-once, see above
  useEffect(() => {
    listUsers().then((loaded) => {
      setUsers(loaded);
      if (!userId && loaded.length > 0) {
        setUserId(String(loaded[0].id));
      }
    });
  }, []);

  return (
    <label>
      Acting as:{" "}
      <select
        value={userId ?? ""}
        onChange={(event) => setUserId(event.target.value)}
        aria-label="Current user"
      >
        {users.map((user) => (
          <option key={user.id} value={user.id}>
            {user.name}
          </option>
        ))}
      </select>
    </label>
  );
}
