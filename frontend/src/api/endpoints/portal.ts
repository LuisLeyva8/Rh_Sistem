import { portalApi } from '../portalClient';
import type { Schemas } from '../types';

export async function exchangePortalToken(
  token: string,
): Promise<Schemas['ExchangeResponse']> {
  const { data } = await portalApi.post<Schemas['ExchangeResponse']>('/api/v1/candidate-portal/exchange', {
    token,
  });
  return data;
}
