import { describe, expect, it } from 'vitest';
import { classify, moveToDeg, plumeLengthKm, pressureForColumn } from './rules';

describe('pressure level (AC-06)', () => {
  it('maps column height', () => {
    expect(pressureForColumn(1.9)).toBe(850);
    expect(pressureForColumn(2.6)).toBe(700);
    expect(pressureForColumn(5)).toBe(700);
    expect(pressureForColumn(5.1)).toBe(500);
  });
  it('wind from 270° → ash toward 90°', () => expect(moveToDeg(270)).toBe(90));
  it('min plume 8 km', () => expect(plumeLengthKm(3, 1)).toBe(8));
});

describe('classification boundaries (AC-11)', () => {
  it('PM10 thresholds', () => {
    expect(classify(null, 50).level).toBe('NONE');
    expect(classify(null, 51).level).toBe('MEDIUM');
    expect(classify(null, 150).level).toBe('MEDIUM');
    expect(classify(null, 151).level).toBe('HIGH');
  });
  it('inside +1 → HIGH even with low PM10', () => expect(classify(1, 10).level).toBe('HIGH'));
  it('overlap → highest (A3)', () => expect(classify(3, 120).level).toBe('MEDIUM'));
  it('+3 without PM10 → UNKNOWN (A5)', () => expect(classify(3, null).level).toBe('UNKNOWN'));
  it('+3 with low PM10 → LOW', () => expect(classify(3, 30).level).toBe('LOW'));
});
