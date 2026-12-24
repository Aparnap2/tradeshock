import { z } from "zod";

const webEnvSchema = z.object({
  NEXT_PUBLIC_API_BASE_URL: z
    .string()
    .url("NEXT_PUBLIC_API_BASE_URL must be a valid URL")
    .default("http://127.0.0.1:8000"),
});

export interface WebEnv {
  readonly apiBaseUrl: string;
}

export function getWebEnv(): WebEnv {
  const parsed = webEnvSchema.safeParse({
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000",
  });
  if (!parsed.success) {
    throw new Error(`Invalid web environment configuration: ${parsed.error.message}`);
  }
  return {
    apiBaseUrl: parsed.data.NEXT_PUBLIC_API_BASE_URL.replace(/\/+$/, ""),
  };
}
