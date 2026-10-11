import { ValueTransformer } from 'typeorm';

// MySQL returns DECIMAL columns as strings. This turns them into numbers.
export const numericTransformer: ValueTransformer = {
  to: (value?: number | null) => value,
  from: (value?: string | number | null) =>
    value === null || value === undefined ? value : Number(value),
};
