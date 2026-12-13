import { useEffect, useRef, useState } from "react";

export function useExpenseMutation() {
  const active = useRef(false);
  const locked = useRef(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);

  async function run(request: () => Promise<void>, onSuccess: () => void) {
    if (locked.current) return;
    locked.current = true;
    setPending(true);
    setError(null);
    try {
      await request();
    } catch {
      if (active.current) {
        setError(
          "The change could not be confirmed. Your input is kept. Retry, or reload the expense to check its latest status.",
        );
        setPending(false);
      }
      locked.current = false;
      return;
    }
    // Host must close on success. Do not misreport a refresh failure as a mutation failure.
    if (active.current) onSuccess();
  }
  return { pending, error, run };
}
