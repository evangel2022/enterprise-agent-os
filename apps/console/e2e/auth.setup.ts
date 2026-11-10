const OIDC_ISSUER =
  process.env.PLAYWRIGHT_OIDC_ISSUER ??
  "http://localhost:8180/realms/enterprise-agent-os-test";
const OIDC_CLIENT_ID = process.env.PLAYWRIGHT_OIDC_CLIENT_ID ?? "enterprise-agent-os-console-test";
const KEYCLOAK_BASE_URL =
  process.env.PLAYWRIGHT_KEYCLOAK_URL ??
  `http://localhost:${process.env.KEYCLOAK_HTTP_PORT ?? "8180"}`;
const KEYCLOAK_REALM = process.env.KEYCLOAK_TEST_REALM ?? "enterprise-agent-os-test";
const KEYCLOAK_CLIENT =
  process.env.KEYCLOAK_TEST_DIRECT_CLIENT ?? "enterprise-agent-os-test-direct";
const KEYCLOAK_USER = process.env.KEYCLOAK_TEST_USER ?? "test-owner";
const KEYCLOAK_PASSWORD = process.env.KEYCLOAK_TEST_USER_PASSWORD;
const CONSOLE_ORIGIN = new URL(
  process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:4173",
).origin;

interface TokenResponse {
  access_token: string;
  id_token?: string;
  refresh_token?: string;
  token_type?: string;
  scope?: string;
  expires_in?: number;
}

function decodeJwt(token: string): Record<string, unknown> {
  const payload = token.split(".")[1];
  if (!payload) {
    throw new Error("Keycloak returned an access token without a JWT payload.");
  }
  return JSON.parse(Buffer.from(payload, "base64url").toString("utf8")) as Record<string, unknown>;
}

async function loadToken(): Promise<string> {
  const provided = process.env.PLAYWRIGHT_AUTH_TOKEN?.trim();
  if (provided) {
    return provided;
  }
  if (!KEYCLOAK_PASSWORD) {
    throw new Error(
      "Playwright authentication requires PLAYWRIGHT_AUTH_TOKEN or KEYCLOAK_TEST_USER_PASSWORD.",
    );
  }
  const response = await fetch(
    `${KEYCLOAK_BASE_URL}/realms/${encodeURIComponent(KEYCLOAK_REALM)}/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "password",
        client_id: KEYCLOAK_CLIENT,
        username: KEYCLOAK_USER,
        password: KEYCLOAK_PASSWORD,
        scope: "openid profile email",
      }),
    },
  );
  if (!response.ok) {
    throw new Error(`Keycloak Direct Grant failed with HTTP ${String(response.status)}.`);
  }
  const payload = (await response.json()) as TokenResponse;
  if (!payload.access_token) {
    throw new Error("Keycloak Direct Grant returned no access token.");
  }
  return payload.access_token;
}

interface AuthStorageState {
  cookies: never[];
  origins: Array<{
    origin: string;
    localStorage: never[];
    sessionStorage: Array<{ name: string; value: string }>;
  }>;
}

export async function createAuthStorageState(): Promise<AuthStorageState> {
  const accessToken = await loadToken();
  const claims = decodeJwt(accessToken);
  const expiresAt = Math.floor(Date.now() / 1000) + 240;
  const user = {
    id_token: undefined,
    session_state: null,
    access_token: accessToken,
    refresh_token: undefined,
    token_type: "Bearer",
    scope: "openid profile email",
    profile: {
      sub: claims.sub,
      iss: claims.iss,
      aud: claims.aud,
      name: typeof claims.name === "string" ? claims.name : KEYCLOAK_USER,
      preferred_username:
        typeof claims.preferred_username === "string" ? claims.preferred_username : KEYCLOAK_USER,
      email: typeof claims.email === "string" ? claims.email : undefined,
    },
    expires_at: expiresAt,
  };
  const storageState = {
    cookies: [],
    origins: [
      {
        origin: CONSOLE_ORIGIN,
        localStorage: [],
        sessionStorage: [
          {
            name: `oidc.user:${OIDC_ISSUER}:${OIDC_CLIENT_ID}`,
            value: JSON.stringify(user),
          },
        ],
      },
    ],
  };
  return storageState;
}
