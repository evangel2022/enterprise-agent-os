import { WebStorageStateStore, type UserManagerSettings } from "oidc-client-ts";

const TEST_ISSUER = "http://localhost:8180/realms/enterprise-agent-os-test";
const TEST_CLIENT_ID = "enterprise-agent-os-console-test";

export interface OidcEnvironment {
  readonly VITE_OIDC_ISSUER?: string;
  readonly VITE_OIDC_CLIENT_ID?: string;
  readonly VITE_OIDC_REDIRECT_URI?: string;
  readonly VITE_OIDC_POST_LOGOUT_REDIRECT_URI?: string;
}

export function resolveOidcConfig(env: OidcEnvironment, origin: string): UserManagerSettings {
  return {
    authority: env.VITE_OIDC_ISSUER ?? TEST_ISSUER,
    client_id: env.VITE_OIDC_CLIENT_ID ?? TEST_CLIENT_ID,
    redirect_uri: env.VITE_OIDC_REDIRECT_URI ?? `${origin}/auth/callback`,
    post_logout_redirect_uri: env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI ?? `${origin}/`,
    response_type: "code",
    scope: "openid profile email",
    loadUserInfo: true,
    automaticSilentRenew: true,
    monitorSession: false,
    disablePKCE: false,
  };
}

export const oidcConfig: UserManagerSettings = {
  ...resolveOidcConfig(import.meta.env, window.location.origin),
  userStore: new WebStorageStateStore({ store: window.sessionStorage }),
};

/**
 * The authorization response contains short-lived OIDC parameters. Remove them
 * from the address bar after react-oidc-context has consumed the response.
 */
export function onSigninCallback(): void {
  const url = new URL(window.location.href);
  url.searchParams.delete("code");
  url.searchParams.delete("state");
  url.searchParams.delete("session_state");
  const nextPath = url.pathname === "/auth/callback" ? "/" : url.pathname;
  window.history.replaceState({}, document.title, `${nextPath}${url.search}`);
}
