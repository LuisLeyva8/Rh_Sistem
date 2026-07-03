import axios from 'axios';
import { getFreshToken } from '../auth/keycloak';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
});

api.interceptors.request.use(async (config) => {
  const token = await getFreshToken();
  config.headers.Authorization = `Bearer ${token}`;
  return config;
});
