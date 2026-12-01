import { api } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/store/authStore";

type AuthResponse = {
  user: AuthUser;
  access: string;
};

export async function registerAccount(payload: {
  email: string;
  username: string;
  password: string;
}): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/register/", payload);
  return data;
}

export async function login(payload: {
  email: string;
  password: string;
}): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/login/", payload);
  return data;
}

export async function logout(): Promise<void> {
  await api.post("/auth/logout/");
}


/**
 * Restore the in-memory session after a full page reload.
 * The refresh token remains in its HttpOnly cookie; only the short-lived
 * access token and public user profile are kept in the Zustand store.
 */
export async function loginWithGoogle(idToken: string): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/google/", { id_token: idToken });
  return data;
}

let restoreInFlight: Promise<void> | null = null;

/**
 * Restore the in-memory session after a full page reload.
 * Coalesce concurrent calls (including React Strict Mode effect replay)
 * because refresh-token rotation makes parallel refresh requests unsafe.
 */
export function restoreSession(): Promise<void> {
  if (restoreInFlight) return restoreInFlight;

  restoreInFlight = (async () => {
    try {
      const { data: tokenData } = await api.post<{ access: string }>("/auth/refresh/");
      useAuthStore.getState().setAccessToken(tokenData.access);

      const { data: user } = await api.get<AuthUser>("/auth/me/");
      useAuthStore.getState().setSession(tokenData.access, user);
    } catch {
      useAuthStore.getState().clearSession();
    }
  })().finally(() => {
    restoreInFlight = null;
  });

  return restoreInFlight;
}
