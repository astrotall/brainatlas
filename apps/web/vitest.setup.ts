import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';
import '@/entities/library';
import '@/entities/workbook';
import '@/features/take-quiz';
import '@/screens/home';
import '@/screens/privacy';

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  document.documentElement.className = '';
  document.documentElement.removeAttribute('lang');
});
