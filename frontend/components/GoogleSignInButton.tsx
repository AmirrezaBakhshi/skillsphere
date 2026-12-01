"use client";

import Script from "next/script";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { loginWithGoogle } from "@/lib/auth";
import { useAuthStore } from "@/store/authStore";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (options: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: { theme: string; size: string; width: number; text: string }
          ) => void;
        };
      };
    };
  }
}

export function GoogleSignInButton() {
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement>(null);
  const [scriptReady, setScriptReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const setSession = useAuthStore((state) => state.setSession);
  const clientId = process.env.NEXT_PUBLIC_GOOGLE_OAUTH_CLIENT_ID;

  useEffect(() => {
    if (!scriptReady || !clientId || !containerRef.current || !window.google) return;

    window.google.accounts.id.initialize({
      client_id: clientId,
      callback: async ({ credential }) => {
        if (!credential) {
          setError("Google did not return an identity token. Please try again.");
          return;
        }

        setBusy(true);
        setError(null);
        try {
          const { access, user } = await loginWithGoogle(credential);
          setSession(access, user);
          router.replace("/dashboard");
        } catch {
          setError("Google sign-in failed. Please try again.");
        } finally {
          setBusy(false);
        }
      },
    });

    containerRef.current.replaceChildren();
    window.google.accounts.id.renderButton(containerRef.current, {
      theme: "outline",
      size: "large",
      width: 320,
      text: "continue_with",
    });
  }, [scriptReady, clientId, router, setSession]);

  if (!clientId) {
    return (
      <p className="mt-3 text-center text-xs text-graphite">
        Google sign-in is unavailable until NEXT_PUBLIC_GOOGLE_OAUTH_CLIENT_ID is configured.
      </p>
    );
  }

  return (
    <div className="mt-3">
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={() => setScriptReady(true)}
        onError={() => setError("Google sign-in could not be loaded.")}
      />
      <div ref={containerRef} className={busy ? "pointer-events-none opacity-50" : ""} />
      {error && <p role="alert" className="mt-2 text-center text-xs text-red-600">{error}</p>}
    </div>
  );
}
