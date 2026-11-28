import { describe, expect, it } from 'vitest';

import { initials } from './pages';

describe('iniciais de nomes', () => {
  it('usa um fallback quando o nome é nulo ou vazio', () => {
    expect(initials(null)).toBe('TH');
    expect(initials('')).toBe('TH');
  });

  it('formata as iniciais de um nome', () => {
    expect(initials('Ana Silva')).toBe('AS');
  });
});
