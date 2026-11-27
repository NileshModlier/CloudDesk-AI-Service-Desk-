const tokens = new Map<string, { value: string; expiresAt: number }>();

export async function cloudRunHeaders(target: string): Promise<Record<string, string>> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (process.env.CLOUD_RUN_AUTH !== "true") {
    return headers;
  }
  const audience = new URL(target).origin;
  headers.authorization = `Bearer ${await identityToken(audience)}`;
  return headers;
}

async function identityToken(audience: string): Promise<string> {
  const cached = tokens.get(audience);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.value;
  }
  const url = new URL("http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity");
  url.searchParams.set("audience", audience);
  const response = await fetch(url, { headers: { "Metadata-Flavor": "Google" } });
  if (!response.ok) {
    throw new Error("The Cloud Run identity token was not issued");
  }
  const value = await response.text();
  tokens.set(audience, { value, expiresAt: Date.now() + 20 * 60 * 1000 });
  return value;
}
