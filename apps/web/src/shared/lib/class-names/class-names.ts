type ClassNamePart = string | false | null | undefined;

const isClassName = (part: ClassNamePart): part is string =>
  typeof part === 'string' && part !== '';

export const classNames = (...parts: ClassNamePart[]): string =>
  parts.filter(isClassName).join(' ');
