import { useSyncExternalStore } from "react";

const STORAGE_KEY = "splitmate.currentUserId";
const listeners = new Set<() => void>();

/**
 * Share the selected demo user across components. The API client reads
 * the same localStorage value and sends it with requests as X-User-Id.
 */
function getSnapshot(): string | null {
  return localStorage.getItem(STORAGE_KEY);
}

function subscribe(onStoreChange: () => void): () => void {
  listeners.add(onStoreChange);
  return () => listeners.delete(onStoreChange);
}

export function getCurrentUserId(): string | null {
  return getSnapshot();
}

export function setCurrentUserId(id: string): void {
  localStorage.setItem(STORAGE_KEY, id);
  for (const listener of listeners) listener();
}

export function useCurrentUser() {
  const userId = useSyncExternalStore(subscribe, getSnapshot);
  return { userId, setUserId: setCurrentUserId };
}
