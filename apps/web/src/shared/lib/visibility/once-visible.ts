export const onceVisible = (
  element: Element,
  onVisible: () => void,
  rootMargin: string,
): (() => void) => {
  if (typeof IntersectionObserver !== 'function') {
    onVisible();
    return () => undefined;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect();
        onVisible();
      }
    },
    { rootMargin },
  );
  observer.observe(element);
  return () => {
    observer.disconnect();
  };
};
