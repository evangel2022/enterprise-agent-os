import { create } from "zustand";
import { persist } from "zustand/middleware";

interface UiState {
  sidebarCollapsed: boolean;
  reduceMotion: boolean;
  toggleSidebar: () => void;
  setSidebarCollapsed: (collapsed: boolean) => void;
  setReduceMotion: (enabled: boolean) => void;
  resetPreferences: () => void;
}

const defaultPreferences = {
  sidebarCollapsed: false,
  reduceMotion: false,
};

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      ...defaultPreferences,
      toggleSidebar: () => {
        set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed }));
      },
      setSidebarCollapsed: (sidebarCollapsed) => {
        set({ sidebarCollapsed });
      },
      setReduceMotion: (reduceMotion) => {
        set({ reduceMotion });
      },
      resetPreferences: () => {
        set({ ...defaultPreferences });
      },
    }),
    {
      name: "eaos.console.preferences",
      version: 1,
      partialize: (state) => ({
        sidebarCollapsed: state.sidebarCollapsed,
        reduceMotion: state.reduceMotion,
      }),
    },
  ),
);
