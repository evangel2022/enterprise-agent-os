import { createContext, useContext, type ReactNode } from "react";

export interface AuthSession {
  accessToken: string | undefined;
  onUnauthorized: () => void;
}

const defaultSession: AuthSession = {
  accessToken: undefined,
  onUnauthorized: () => undefined,
};

const AuthSessionContext = createContext<AuthSession>(defaultSession);

export function AuthSessionProvider({
  accessToken,
  onUnauthorized,
  children,
}: AuthSession & { children: ReactNode }) {
  return (
    <AuthSessionContext.Provider value={{ accessToken, onUnauthorized }}>
      {children}
    </AuthSessionContext.Provider>
  );
}

export function useAuthSession(): AuthSession {
  return useContext(AuthSessionContext);
}
