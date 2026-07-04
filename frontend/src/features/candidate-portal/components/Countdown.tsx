import { Clock } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

interface CountdownProps {
  /** Momento (epoch ms) en el que expira el tiempo. */
  deadline: number;
  onExpire: () => void;
}

function formatRemaining(ms: number): string {
  const totalSeconds = Math.max(0, Math.floor(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

export function Countdown({ deadline, onExpire }: CountdownProps) {
  const [remaining, setRemaining] = useState(() => deadline - Date.now());
  const expiredRef = useRef(false);

  useEffect(() => {
    const interval = window.setInterval(() => {
      const next = deadline - Date.now();
      setRemaining(next);
      if (next <= 0 && !expiredRef.current) {
        expiredRef.current = true;
        onExpire();
      }
    }, 1000);
    return () => window.clearInterval(interval);
  }, [deadline, onExpire]);

  const low = remaining < 60_000;

  return (
    <div
      className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm font-semibold ${
        low ? 'bg-red-50 text-red-600' : 'bg-slate-100 text-slate-600'
      }`}
    >
      <Clock className="h-4 w-4" aria-hidden />
      {formatRemaining(remaining)}
    </div>
  );
}
