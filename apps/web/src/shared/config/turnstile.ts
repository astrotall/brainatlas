import { z } from 'zod';

export const TURNSTILE_ORIGIN = 'https://challenges.cloudflare.com';

export const TURNSTILE_SCRIPT_URL = `${TURNSTILE_ORIGIN}/turnstile/v0/api.js?render=explicit`;

export const TURNSTILE_TEST_SITE_KEY = '1x00000000000000000000AA';

const TEST_SITE_KEY_PATTERN = /^[123]x0{20}[A-Z]{2}$/u;

const siteKeySchema = z.string().trim().min(1);

export interface SiteKeyEnvironment {
  value: string | undefined;
  isProduction: boolean;
}

export const resolveTurnstileSiteKey = ({
  value,
  isProduction,
}: SiteKeyEnvironment): string | null => {
  const result = siteKeySchema.safeParse(value);
  if (!result.success) {
    return isProduction ? null : TURNSTILE_TEST_SITE_KEY;
  }
  return isProduction && TEST_SITE_KEY_PATTERN.test(result.data) ? null : result.data;
};

export const TURNSTILE_SITE_KEY = resolveTurnstileSiteKey({
  value: process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY,
  isProduction: process.env.NODE_ENV === 'production',
});
