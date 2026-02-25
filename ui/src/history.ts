import { useCallback, useMemo, useRef, useState } from "react";

export type HistoryState<T> = {
  past: T[];
  present: T;
  future: T[];
};

export function useHistoryState<T>(initial: T, keyOf: (s: T) => string) {
  const [hist, setHist] = useState<HistoryState<T>>({ past: [], present: initial, future: [] });
  const lastKeyRef = useRef<string>(keyOf(initial));

  const canUndo = hist.past.length > 0;
  const canRedo = hist.future.length > 0;

  const push = useCallback(
    (next: T) => {
      const k = keyOf(next);
      if (k === lastKeyRef.current) return;
      setHist((h) => ({ past: h.past.concat([h.present]), present: next, future: [] }));
      lastKeyRef.current = k;
    },
    [keyOf]
  );

  const reset = useCallback(
    (next: T) => {
      setHist({ past: [], present: next, future: [] });
      lastKeyRef.current = keyOf(next);
    },
    [keyOf]
  );

  const undo = useCallback(() => {
    setHist((h) => {
      if (!h.past.length) return h;
      const prev = h.past[h.past.length - 1];
      const past = h.past.slice(0, -1);
      const future = [h.present, ...h.future];
      lastKeyRef.current = keyOf(prev);
      return { past, present: prev, future };
    });
  }, [keyOf]);

  const redo = useCallback(() => {
    setHist((h) => {
      if (!h.future.length) return h;
      const next = h.future[0];
      const future = h.future.slice(1);
      const past = h.past.concat([h.present]);
      lastKeyRef.current = keyOf(next);
      return { past, present: next, future };
    });
  }, [keyOf]);

  return useMemo(
    () => ({
      past: hist.past,
      present: hist.present,
      future: hist.future,
      canUndo,
      canRedo,
      push,
      reset,
      undo,
      redo,
    }),
    [hist, canUndo, canRedo, push, reset, undo, redo]
  );
}
