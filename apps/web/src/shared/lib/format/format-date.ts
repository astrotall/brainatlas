const DATE_FORMAT: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long', year: 'numeric' };

const DAY_MONTH_FORMAT: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long' };

export const formatDayMonth = (isoDate: string, locale: string): string => {
  const date = new Date(isoDate);
  return Number.isNaN(date.getTime())
    ? ''
    : new Intl.DateTimeFormat(locale, DAY_MONTH_FORMAT).format(date);
};

export const formatDate = (isoDate: string, locale: string): string => {
  const date = new Date(isoDate);
  return Number.isNaN(date.getTime())
    ? ''
    : new Intl.DateTimeFormat(locale, DATE_FORMAT).format(date);
};
