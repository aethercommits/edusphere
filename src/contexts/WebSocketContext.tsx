import React, { createContext, useContext } from 'react';

interface WSContextValue {
  connected: boolean;
  lastEvent: any;
  dismissLastEvent: () => void;
}

const WSContext = createContext<WSContextValue>({
  connected: true,
  lastEvent: null,
  dismissLastEvent: () => {},
});

export function WebSocketProvider({ children }: { children: React.ReactNode }) {
  return (
    <WSContext.Provider value={{ connected: true, lastEvent: null, dismissLastEvent: () => {} }}>
      {children}
    </WSContext.Provider>
  );
}

export function useWebSocketEvents() {
  return useContext(WSContext);
}
