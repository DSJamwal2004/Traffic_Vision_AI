/**
 * Token persistence abstraction.
 */

const TOKEN_KEY = 'traffic_vision_token';

export const authStorage = {
  getToken: (): string | null => {
    return localStorage.getItem(TOKEN_KEY);
  },
  
  setToken: (token: string): void => {
    localStorage.setItem(TOKEN_KEY, token);
  },
  
  removeToken: (): void => {
    localStorage.removeItem(TOKEN_KEY);
  },
  
  hasToken: (): boolean => {
    return !!localStorage.getItem(TOKEN_KEY);
  }
};
