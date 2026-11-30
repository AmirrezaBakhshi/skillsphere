import axios, { type InternalAxiosRequestConfig } from "axios";
import { useAuthStore } from "@/store/authStore";

const baseURL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL,
  withCredentials: true,
});

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;

async function getCsrfToken(): Promise<string> {
  if (csrfToken) return csrfToken;
  csrfRequest ??= axios
    .get(`${baseURL}/auth/csrf/`, { withCredentials: true })
    .then((response) => {
      csrfToken = response.data.csrfToken as string;
      return csrfToken;
    })
    .finally(() => {
      csrfRequest = null;
    });
  return csrfRequest;
}

function isUnsafeMethod(method?: string): boolean {
  return ["post", "put", "patch", "delete"].includes((method ?? "get").toLowerCase());
}

api.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (isUnsafeMethod(config.method)) {
    config.headers["X-CSRFToken"] = await getCsrfToken();
  }
  return config;
});

let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const csrf = await getCsrfToken();
  const response = await axios.post(
    `${baseURL}/auth/refresh/`,
    {},
    { withCredentials: true, headers: { "X-CSRFToken": csrf } }
  );
  const newAccessToken = response.data.access as string;
  useAuthStore.getState().setAccessToken(newAccessToken);
  return newAccessToken;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const isAuthEndpoint = ["/auth/login/", "/auth/register/", "/auth/google/", "/auth/refresh/"].some((p) =>
      originalRequest?.url?.includes(p)
    );

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isAuthEndpoint) {
      originalRequest._retry = true;
      try {
        refreshInFlight = refreshInFlight ?? refreshAccessToken();
        const newAccessToken = await refreshInFlight;
        refreshInFlight = null;
        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return api(originalRequest);
      } catch (refreshError) {
        refreshInFlight = null;
        useAuthStore.getState().clearSession();
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);
