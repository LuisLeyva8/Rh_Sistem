type AuthEvent = 'session-expired' | 'session-refreshed';
type Listener = () => void;

const listeners = new Map<AuthEvent, Set<Listener>>();

/** Pub/sub mínimo para eventos de autenticación (evita acoplar axios a React). */
export const authEvents = {
  on(event: AuthEvent, listener: Listener): () => void {
    const set = listeners.get(event) ?? new Set<Listener>();
    set.add(listener);
    listeners.set(event, set);
    return () => set.delete(listener);
  },
  emit(event: AuthEvent): void {
    listeners.get(event)?.forEach((listener) => listener());
  },
};
