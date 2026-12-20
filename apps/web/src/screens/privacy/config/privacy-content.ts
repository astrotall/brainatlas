export const PRIVACY_UPDATED_AT = '2026-12-20';

export const PRIVACY_SECTIONS = [
  'device',
  'visits',
  'reviews',
  'questions',
  'turnstile',
  'hosting',
  'links',
  'contact',
] as const;

export const THIRD_PARTY_POLICIES = [
  { id: 'cloudflare', href: 'https://www.cloudflare.com/privacypolicy/' },
  { id: 'vercel', href: 'https://vercel.com/legal/privacy-policy' },
  { id: 'upstash', href: 'https://upstash.com/trust/privacy.pdf' },
] as const;
