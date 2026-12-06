import { classNames } from '@/shared/lib';

export const sectionsClassName = (isFloating: boolean, isTucked: boolean): string =>
  classNames(
    'hidden gap-6 lg:flex xl:gap-8',
    isFloating &&
      'fixed inset-x-0 top-3 mx-auto w-fit animate-float-in rounded-full border border-line bg-page px-7 shadow-lg transition-[translate,opacity] duration-200 ease-out motion-reduce:animate-none motion-reduce:transition-none',
    isTucked &&
      'pointer-events-none -translate-y-20 opacity-0 focus-within:pointer-events-auto focus-within:translate-y-0 focus-within:opacity-100',
  );
