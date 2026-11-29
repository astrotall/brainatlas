const PLURAL_SUFFIX = /_(zero|one|two|few|many|other)$/u;

const keyPaths = (value: unknown, prefix: string): string[] => {
  if (typeof value !== 'object' || value === null) {
    return [prefix.replace(PLURAL_SUFFIX, '')];
  }
  return Object.entries(value).flatMap(([key, child]) =>
    keyPaths(child, prefix === '' ? key : `${prefix}.${key}`),
  );
};

export const translationKeys = (bundle: unknown): string[] =>
  [...new Set(keyPaths(bundle, ''))].sort();
