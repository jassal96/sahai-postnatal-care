import { createContext, useContext, useEffect, useState } from "react";

const NetContext = createContext({ online: true });

export function NetProvider({ children }) {
  const [online, setOnline] = useState(typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return <NetContext.Provider value={{ online }}>{children}</NetContext.Provider>;
}

export function useNet() {
  return useContext(NetContext);
}
