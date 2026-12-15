import { create } from "zustand";
import type { User } from "../lib/types";

interface AuthState {
  user: User | null;
  token: string | null;
  status: "loading" | "in" | "out";
  /** Where to go right after signing in (handled by the public-route guard). */
  next: string | null;
  set: (user: User, token: string, next?: string) => void;
  setUser: (user: User) => void;
  clear: () => void;
}

/** Access token is kept in memory only; the refresh token is an httpOnly cookie. */
export const useAuth = create<AuthState>((set) => ({
  user: null,
  token: null,
  status: "loading",
  next: null,
  set: (user, token, next) => set({ user, token, status: "in", next: next ?? null }),
  setUser: (user) => set({ user }),
  clear: () => set({ user: null, token: null, status: "out", next: null }),
}));
