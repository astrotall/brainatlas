export type RandomSource = () => number;

export const shuffle = <Value>(values: readonly Value[], random: RandomSource): Value[] => {
  const result = [...values];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(random() * (index + 1));
    const current = result[index];
    const swapped = result[swapIndex];
    if (current !== undefined && swapped !== undefined) {
      result[index] = swapped;
      result[swapIndex] = current;
    }
  }
  return result;
};
