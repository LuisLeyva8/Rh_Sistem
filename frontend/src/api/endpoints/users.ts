import { api } from '../client';

export interface Me {
  sub: string;
  username: string | null;
  email: string | null;
  full_name: string | null;
  roles: string[];
  tenant_id: string | null;
}

export async function fetchMe(): Promise<Me> {
  const { data } = await api.get<Me>('/api/v1/me');
  return data;
}
