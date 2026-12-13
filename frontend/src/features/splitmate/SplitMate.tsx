import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../api/client";
import {
  addGroupMember,
  createGroup,
  deleteGroup,
  listGroupMembers,
  listGroups,
  removeGroupMember,
} from "../../api/groups";
import type { Group, GroupMember } from "../../api/groups";
import { listUsers } from "../../api/users";
import type { User } from "../../api/users";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { CarpoolCredits } from "../carpool/CarpoolCredits";
import { FairnessReport } from "../carpool/FairnessReport";
import { BalanceSummary, type ExpenseSnapshot } from "./BalanceSummary";
import { DeletableExpenseHistory } from "./DeletableExpenseHistory";
import { HomePage } from "./HomePage";
import { RecordExpenseDialog } from "./record-expense/RecordExpenseDialog";
import "./splitmate.css";

type Dialog = "create-group" | "add-member" | null;

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    try {
      const body = JSON.parse(error.message) as { detail?: string };
      if (body.detail) return body.detail;
    } catch {
      // Keep the response text when it isn't JSON.
    }
  }
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

/** Shared page layout with live group and member data from the API. */
export function SplitMate({ selectedGroupId }: { selectedGroupId?: number | null } = {}) {
  const { userId } = useCurrentUser();
  return (
    <SharedSession
      key={`${userId ?? "default"}:${selectedGroupId ?? "auto"}`}
      initialGroupId={selectedGroupId}
    />
  );
}
function SharedSession({ initialGroupId }: { initialGroupId?: number | null }) {
  const { userId } = useCurrentUser();
  const [activeTab, setActiveTab] = useState<"expenses" | "report">("expenses");
  const [reportFiltersSlot, setReportFiltersSlot] = useState<HTMLDivElement | null>(null);
  const [recording, setRecording] = useState(false);
  const [expenseRefreshKey, setExpenseRefreshKey] = useState(0);
  const [carpoolRefreshKey, setCarpoolRefreshKey] = useState(0);
  const [balanceSnapshot, setBalanceSnapshot] = useState<{
    groupId: number | null;
    refreshKey: number;
    value: ExpenseSnapshot;
  } | null>(null);
  const [groups, setGroups] = useState<Group[]>([]);
  const [selectedGroupId, setSelectedGroupId] = useState<number | null>(initialGroupId ?? null);
  const [view, setView] = useState<"home" | "group">(initialGroupId == null ? "home" : "group");
  const [members, setMembers] = useState<GroupMember[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [groupName, setGroupName] = useState("");
  const [memberUserId, setMemberUserId] = useState("");
  const [loadingGroups, setLoadingGroups] = useState(true);
  const [loadingMembers, setLoadingMembers] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const onSnapshot = useCallback(
    (value: ExpenseSnapshot) => {
      setBalanceSnapshot({
        groupId: selectedGroupId,
        refreshKey: expenseRefreshKey,
        value,
      });
    },
    [selectedGroupId, expenseRefreshKey],
  );
  const snapshot =
    balanceSnapshot?.groupId === selectedGroupId &&
    balanceSnapshot?.refreshKey === expenseRefreshKey
      ? balanceSnapshot.value
      : null;
  const selectedGroup = groups.find((group) => group.id === selectedGroupId) ?? null;
  // The API falls back to the first user when no acting user is stored.
  const currentUserId = userId ?? (users[0] ? String(users[0].id) : null);
  const isGroupOwner =
    selectedGroup?.created_by != null && currentUserId === String(selectedGroup.created_by);
  const availableUsers = useMemo(
    () => users.filter((user) => !members.some((member) => member.user_id === user.id)),
    [members, users],
  );

  // biome-ignore lint/correctness/useExhaustiveDependencies: reload retries the group request.
  useEffect(() => {
    let active = true;
    setLoadingGroups(true);
    setError(null);
    Promise.all([listGroups(), listUsers()])
      .then(([loadedGroups, loadedUsers]) => {
        if (!active) return;
        setGroups(loadedGroups);
        setUsers(loadedUsers);
        if (initialGroupId === undefined) setSelectedGroupId(loadedGroups[0]?.id ?? null);
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoadingGroups(false);
      });
    return () => {
      active = false;
    };
  }, [initialGroupId, reload]);

  useEffect(() => {
    if (view === "home" || selectedGroupId === null) {
      setMembers([]);
      setLoadingMembers(false);
      return;
    }
    let active = true;
    setMembers([]);
    setLoadingMembers(true);
    listGroupMembers(selectedGroupId)
      .then((loadedMembers) => {
        if (active) setMembers(loadedMembers);
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoadingMembers(false);
      });
    return () => {
      active = false;
    };
  }, [selectedGroupId, view]);

  async function handleCreateGroup(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanName = groupName.trim();
    if (!cleanName) {
      setError("Enter a group name.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const group = await createGroup(cleanName);
      setGroups((current) => [...current, group]);
      setSelectedGroupId(group.id);
      setView("group");
      setGroupName("");
      setDialog(null);
    } catch (createError: unknown) {
      setError(errorMessage(createError));
    } finally {
      setSaving(false);
    }
  }

  async function handleAddMember(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selectedGroupId === null || !memberUserId) return;
    setSaving(true);
    setError(null);
    try {
      const member = await addGroupMember(selectedGroupId, Number(memberUserId));
      setMembers((current) => [...current, member]);
      setMemberUserId("");
      setDialog(null);
    } catch (addError: unknown) {
      setError(errorMessage(addError));
    } finally {
      setSaving(false);
    }
  }

  async function handleRemoveMember(member: GroupMember) {
    if (
      selectedGroupId === null ||
      !window.confirm(`Remove ${member.name} from ${selectedGroup?.name ?? "this group"}?`)
    ) {
      return;
    }
    setError(null);
    try {
      await removeGroupMember(selectedGroupId, member.user_id);
      setMembers((current) => current.filter((currentMember) => currentMember.id !== member.id));
    } catch (removeError: unknown) {
      setError(errorMessage(removeError));
    }
  }

  async function handleDeleteGroup(group: Group) {
    if (!window.confirm(`Delete “${group.name}” and all of its expenses? This cannot be undone.`)) {
      return;
    }
    setError(null);
    try {
      await deleteGroup(group.id);
      const remainingGroups = groups.filter((currentGroup) => currentGroup.id !== group.id);
      setGroups(remainingGroups);
      if (selectedGroupId === group.id) {
        setSelectedGroupId(remainingGroups[0]?.id ?? null);
        if (remainingGroups.length === 0) setView("home");
      }
    } catch (deleteError: unknown) {
      setError(errorMessage(deleteError));
    }
  }

  function openDialog(nextDialog: Dialog) {
    setError(null);
    setDialog(nextDialog);
  }

  return (
    <div className="splitmate-app">
      {recording && selectedGroupId !== null && (
        <RecordExpenseDialog
          key={selectedGroupId}
          groupId={selectedGroupId}
          onClose={() => setRecording(false)}
          onSaved={() => {
            setRecording(false);
            setExpenseRefreshKey((key) => key + 1);
          }}
        />
      )}
      <aside className="sidebar" aria-label="Group navigation">
        <div className="brand">
          <span className="brand-mark">s</span>splitmate
          <span className="brand-dot">.</span>
        </div>
        <button
          className={`nav-overview${view === "home" ? " active" : ""}`}
          onClick={() => {
            setError(null);
            setView("home");
          }}
          type="button"
        >
          <span aria-hidden="true">▦</span> Home
        </button>
        <div className="group-list" aria-label="Your groups">
          {loadingGroups ? (
            <p className="group-list-message">Loading groups…</p>
          ) : groups.length === 0 ? (
            <p className="group-list-message">No groups yet.</p>
          ) : (
            groups.map((group) => (
              <div className="group-list-entry" key={group.id}>
                <button
                  className={`group-list-item${view === "group" && group.id === selectedGroupId ? " selected" : ""}`}
                  onClick={() => {
                    setError(null);
                    setSelectedGroupId(group.id);
                    setView("group");
                  }}
                  type="button"
                >
                  {group.name}
                </button>
                {currentUserId === String(group.created_by) && (
                  <button
                    aria-label={`Delete group ${group.name}`}
                    className="group-delete"
                    onClick={() => handleDeleteGroup(group)}
                    title={`Delete ${group.name}`}
                    type="button"
                  >
                    ×
                  </button>
                )}
              </div>
            ))
          )}
        </div>
        <button className="new-group" onClick={() => openDialog("create-group")} type="button">
          ＋ Create a group
        </button>
      </aside>
      <div className="main-shell">
        <main>
          {error && !dialog && (
            <div className="form-error page-error" role="alert">
              {error}
              <button type="button" onClick={() => setReload((value) => value + 1)}>
                Retry groups
              </button>
              <button aria-label="Dismiss error" onClick={() => setError(null)} type="button">
                ×
              </button>
            </div>
          )}
          {view === "home" ? (
            <HomePage
              groups={groups}
              loadingGroups={loadingGroups}
              onCreateGroup={() => openDialog("create-group")}
              onOpenGroup={(groupId) => {
                setError(null);
                setSelectedGroupId(groupId);
                setView("group");
              }}
            />
          ) : (
            <>
              <section className="page-heading">
                <div>
                  <h1>{selectedGroup?.name ?? "Group overview"}</h1>
                </div>
                <button
                  className="button primary"
                  disabled={
                    !selectedGroup ||
                    loadingMembers ||
                    !members.some((member) => String(member.user_id) === currentUserId)
                  }
                  onClick={() => setRecording(true)}
                  type="button"
                >
                  add
                </button>
              </section>
              <section className="member-strip" aria-label="Group members">
                <div className="member-list" aria-live="polite">
                  {loadingMembers ? (
                    <span>Loading members…</span>
                  ) : (
                    <>
                      {members.map((member) => (
                        <span className="member-chip" key={member.id}>
                          <span className="avatar" aria-hidden="true">
                            {member.name.slice(0, 1).toUpperCase()}
                          </span>
                          <span>{member.name}</span>
                          {isGroupOwner && member.user_id !== selectedGroup?.created_by && (
                            <button
                              aria-label={`Remove ${member.name}`}
                              className="member-remove"
                              onClick={() => handleRemoveMember(member)}
                              title={`Remove ${member.name} from group`}
                              type="button"
                            >
                              ×
                            </button>
                          )}
                        </span>
                      ))}
                      <span className="member-count">
                        {members.length} {members.length === 1 ? "member" : "members"}
                      </span>
                    </>
                  )}
                </div>
                <button
                  className="text-button"
                  disabled={!selectedGroup || !isGroupOwner}
                  onClick={() => openDialog("add-member")}
                  type="button"
                >
                  ＋ Add member
                </button>
              </section>
              <BalanceSummary
                snapshot={snapshot}
                userId={currentUserId}
                selected={selectedGroup !== null}
                members={members}
              />
              <div className="content-grid">
                <section className="expense-panel" aria-label="Expense history">
                  <div className="tabs">
                    {(["expenses", "report"] as const).map((tab) => (
                      <button
                        type="button"
                        key={tab}
                        className={`tab${activeTab === tab ? " active" : ""}`}
                        aria-pressed={activeTab === tab}
                        onClick={() => setActiveTab(tab)}
                      >
                        {tab === "expenses" ? "Expenses" : "Report"}
                      </button>
                    ))}
                    {activeTab === "report" && (
                      <div className="report-filters-slot" ref={setReportFiltersSlot} />
                    )}
                  </div>
                  <div hidden={activeTab !== "expenses"}>
                    <div className="table-heading">
                      <span>EXPENSE</span>
                      <span>AMOUNT</span>
                      <span>ACTIONS</span>
                    </div>
                    <DeletableExpenseHistory
                      onSnapshot={onSnapshot}
                      onChanged={() => setCarpoolRefreshKey((value) => value + 1)}
                      groupId={selectedGroupId}
                      refreshKey={expenseRefreshKey}
                    />
                  </div>
                  {activeTab === "report" && (
                    <FairnessReport
                      key={`${selectedGroupId}:${members.map((member) => member.user_id).join(",")}`}
                      groupId={selectedGroupId}
                      refreshKey={expenseRefreshKey + carpoolRefreshKey}
                      filtersTarget={reportFiltersSlot}
                    />
                  )}
                </section>
              </div>
              {selectedGroupId !== null && (
                <CarpoolCredits
                  key={`${selectedGroupId}:${members.map((member) => member.user_id).join(",")}`}
                  groupId={selectedGroupId}
                  refreshKey={expenseRefreshKey + carpoolRefreshKey}
                />
              )}
              <footer className="page-footer">
                Shared page layout · Feature areas ready for the team
              </footer>
            </>
          )}
        </main>
      </div>

      {dialog && (
        <div className="modal-backdrop">
          <dialog
            aria-labelledby="dialog-title"
            aria-modal="true"
            className={`group-dialog${dialog === "create-group" ? " create-group-dialog" : ""}`}
            open
          >
            <button
              aria-label="Close dialog"
              className="dialog-close"
              disabled={saving}
              onClick={() => setDialog(null)}
              type="button"
            >
              ×
            </button>
            {dialog === "create-group" ? (
              <form onSubmit={handleCreateGroup}>
                <h2 id="dialog-title" className="expense-visually-hidden">
                  Create a group
                </h2>
                <label htmlFor="group-name">Group name</label>
                <input
                  id="group-name"
                  maxLength={200}
                  onChange={(event) => setGroupName(event.target.value)}
                  required
                  value={groupName}
                />
                {error && (
                  <p className="form-error" role="alert">
                    {error}
                  </p>
                )}
                <div className="dialog-actions">
                  <button
                    className="button"
                    disabled={saving}
                    onClick={() => setDialog(null)}
                    type="button"
                  >
                    Cancel
                  </button>
                  <button className="button primary" disabled={saving} type="submit">
                    {saving ? "Creating…" : "Create group"}
                  </button>
                </div>
              </form>
            ) : (
              <form onSubmit={handleAddMember}>
                <span className="eyebrow">GROUP MEMBERS</span>
                <h2 id="dialog-title">Add a member</h2>
                <p>Select an existing user to add to {selectedGroup?.name ?? "this group"}.</p>
                <label htmlFor="member-user">Member</label>
                <select
                  id="member-user"
                  onChange={(event) => setMemberUserId(event.target.value)}
                  required
                  value={memberUserId}
                >
                  <option value="">Choose a user</option>
                  {availableUsers.map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.name} ({user.email})
                    </option>
                  ))}
                </select>
                {availableUsers.length === 0 && (
                  <p className="form-hint">All available users are already in this group.</p>
                )}
                {error && (
                  <p className="form-error" role="alert">
                    {error}
                  </p>
                )}
                <div className="dialog-actions">
                  <button
                    className="button"
                    disabled={saving}
                    onClick={() => setDialog(null)}
                    type="button"
                  >
                    Cancel
                  </button>
                  <button
                    className="button primary"
                    disabled={saving || !memberUserId}
                    type="submit"
                  >
                    {saving ? "Adding…" : "Add member"}
                  </button>
                </div>
              </form>
            )}
          </dialog>
        </div>
      )}
    </div>
  );
}
