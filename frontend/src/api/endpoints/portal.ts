import { portalApi } from '../portalClient';
import type { Schemas, TenantTextSize, TenantThemeStyle } from '../types';

/** `theme_style`/`text_size`/`primary_color`/`secondary_color`: no generados aún
 * del OpenAPI estático (`gen:api` lee un doc manual), tipados a mano hasta la
 * próxima regen. */
export type ExchangeResponse = Schemas['ExchangeResponse'] & {
  theme_style: TenantThemeStyle;
  text_size: TenantTextSize;
  primary_color: string | null;
  secondary_color: string | null;
  title_color: string | null;
  subtitle_color: string | null;
  button_text_color: string | null;
  input_text_color: string | null;
};

export async function exchangePortalToken(token: string): Promise<ExchangeResponse> {
  const { data } = await portalApi.post<ExchangeResponse>('/api/v1/candidate-portal/exchange', {
    token,
  });
  return data;
}
