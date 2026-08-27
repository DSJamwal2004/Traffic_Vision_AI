/**
 * api/auth-events.ts
 *
 * Framework-independent event abstraction for session events.
 * This prevents circular dependencies between the API client and React contexts.
 */

type AuthCallback = () => void;

class AuthEventEmitter {
  private callbacks: Set<AuthCallback> = new Set();

  subscribe(callback: AuthCallback) {
    this.callbacks.add(callback);
    return () => {
      this.callbacks.delete(callback);
    };
  }

  emitUnauthorized() {
    this.callbacks.forEach(cb => cb());
  }
}

export const authEvents = new AuthEventEmitter();
