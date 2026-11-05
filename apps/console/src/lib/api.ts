/**
 * Local development and same-origin container deployments both use /api/v1.
 * Override VITE_API_BASE_URL only when the API is hosted on another origin.
 */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
