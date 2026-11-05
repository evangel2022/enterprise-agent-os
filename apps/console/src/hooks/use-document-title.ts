import { useEffect } from "react";

export function useDocumentTitle(title: string): void {
  useEffect(() => {
    const previous = document.title;
    document.title = `${title} · Enterprise Agent OS`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}
