import { describe, expect, it } from "vitest";

import { resolveOidcConfig } from "./oidc";

describe("OIDC configuration", () => {
  it("uses the local Keycloak test realm and console client defaults", () => {
    const config = resolveOidcConfig({}, "http://localhost:5173");

    expect(config.authority).toBe("http://localhost:8180/realms/enterprise-agent-os-test");
    expect(config.client_id).toBe("enterprise-agent-os-console-test");
    expect(config.redirect_uri).toBe("http://localhost:5173/auth/callback");
    expect(config.post_logout_redirect_uri).toBe("http://localhost:5173/");
    expect(config.response_type).toBe("code");
    expect(config.scope).toBe("openid profile email");
    expect(config.disablePKCE).toBe(false);
  });

  it("honors explicit environment overrides", () => {
    const config = resolveOidcConfig(
      {
        VITE_OIDC_ISSUER: "https://issuer.example.test/realms/eaos",
        VITE_OIDC_CLIENT_ID: "console-prod",
        VITE_OIDC_REDIRECT_URI: "https://console.example.test/auth/callback",
        VITE_OIDC_POST_LOGOUT_REDIRECT_URI: "https://console.example.test/",
      },
      "https://console.example.test",
    );

    expect(config.authority).toBe("https://issuer.example.test/realms/eaos");
    expect(config.client_id).toBe("console-prod");
    expect(config.redirect_uri).toBe("https://console.example.test/auth/callback");
    expect(config.post_logout_redirect_uri).toBe("https://console.example.test/");
  });
});
