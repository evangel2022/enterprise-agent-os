const NOTICE_KEY = "eaos.auth.notice";

export function setAuthNotice(message: string): void {
  try {
    window.sessionStorage.setItem(NOTICE_KEY, message);
  } catch {
    // Session storage can be unavailable in restricted browser contexts.
  }
}

export function consumeAuthNotice(): string | undefined {
  try {
    const message = window.sessionStorage.getItem(NOTICE_KEY);
    if (message) {
      window.sessionStorage.removeItem(NOTICE_KEY);
      return message;
    }
  } catch {
    // Treat unavailable storage as no notice.
  }
  return undefined;
}
