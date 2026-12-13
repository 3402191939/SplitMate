import type { Group } from "../../api/groups";

type Props = {
  groups: Group[];
  loadingGroups: boolean;
  onCreateGroup: () => void;
  onOpenGroup: (groupId: number) => void;
};

export function HomePage({ groups, loadingGroups, onCreateGroup, onOpenGroup }: Props) {
  return (
    <div className="home-page">
      <section className="home-welcome" aria-labelledby="home-title">
        <h1 id="home-title">
          Shared moments.
          <br />
          Simple splits.
        </h1>
      </section>

      <section className="home-groups" aria-labelledby="home-groups-title">
        <div className="home-groups-heading">
          <div>
            <h2 id="home-groups-title">My groups</h2>
          </div>
          {!loadingGroups && <span className="home-group-count">{groups.length} groups</span>}
        </div>

        <div className="home-group-grid" aria-busy={loadingGroups}>
          {loadingGroups ? (
            <p className="home-groups-message">Loading groups…</p>
          ) : (
            <>
              {groups.map((group) => (
                <article className="home-group-card" key={group.id}>
                  <span className="home-group-initial" aria-hidden="true">
                    {group.name.slice(0, 1).toUpperCase() || "?"}
                  </span>
                  <h3>{group.name}</h3>
                  <p>Your shared expense space</p>
                  <button
                    className="home-open-group"
                    onClick={() => onOpenGroup(group.id)}
                    type="button"
                  >
                    <span>Open group</span>
                    <span aria-hidden="true">↗</span>
                  </button>
                </article>
              ))}
              <button
                className="home-create-card"
                aria-label="Create a group"
                onClick={onCreateGroup}
                type="button"
              >
                <span className="home-create-plus" aria-hidden="true">
                  +
                </span>
              </button>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
