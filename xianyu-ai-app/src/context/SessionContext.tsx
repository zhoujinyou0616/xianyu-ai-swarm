import React, { createContext, useContext } from 'react';

export interface SessionContextValue {
  apiBaseUrl: string | null;
  token: string | null;
  username: string | null;
  signOut: () => Promise<void>;
  resetConnection: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue>({
  apiBaseUrl: null,
  token: null,
  username: null,
  signOut: async () => {},
  resetConnection: async () => {},
});

export function SessionProvider({
  children,
  value,
}: React.PropsWithChildren<{ value: SessionContextValue }>) {
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  return useContext(SessionContext);
}
