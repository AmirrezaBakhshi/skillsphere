"use client";

import { useEffect, useState } from "react";
import { restoreSession } from "@/lib/auth";

export function AuthBootstrap({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;
    restoreSession().finally(() => {
      if (active) setReady(true);
    });
    return () => {
      active = false;
    };
  }, []);

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-paper text-sm text-graphite">
        Restoring your session…
      </main>
    );
  }

  return <>{children}</>;
}
