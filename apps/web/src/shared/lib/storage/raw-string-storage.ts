import type { PersistStorage, StorageValue } from 'zustand/middleware';
import type { StorageKey } from '@/shared/config';

const PERSISTED_VERSION = 0;

const browserStorage = (): Storage | null => {
  try {
    return typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    return null;
  }
};

export const readStoredString = (key: StorageKey): string | null => {
  try {
    return browserStorage()?.getItem(key) ?? null;
  } catch {
    return null;
  }
};

export const writeStoredString = (key: StorageKey, value: string): boolean => {
  try {
    const storage = browserStorage();
    storage?.setItem(key, value);
    return storage !== null;
  } catch {
    return false;
  }
};

export const removeStoredString = (key: StorageKey): void => {
  try {
    browserStorage()?.removeItem(key);
  } catch {
    return;
  }
};

export interface RawStringStorageOptions<State> {
  key: StorageKey;
  parse: (raw: string) => State;
  serialize: (state: State) => string;
}

export const createRawStringStorage = <State>({
  key,
  parse,
  serialize,
}: RawStringStorageOptions<State>): PersistStorage<State> => ({
  getItem: (): StorageValue<State> | null => {
    const raw = readStoredString(key);
    return raw === null ? null : { state: parse(raw), version: PERSISTED_VERSION };
  },
  setItem: (_name, value): void => {
    writeStoredString(key, serialize(value.state));
  },
  removeItem: (): void => {
    removeStoredString(key);
  },
});
