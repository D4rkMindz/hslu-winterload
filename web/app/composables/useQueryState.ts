type Scalar = string | number | boolean

/** Parse a raw query value to the type of `fallback`; invalid input gives `fallback`. */
export function parseQueryValue<T extends Scalar>(raw: unknown, fallback: T): T {
  const s = Array.isArray(raw) ? raw[0] : raw
  if (typeof s !== 'string') return fallback
  if (typeof fallback === 'number') {
    const n = Number(s)
    return (s.trim() !== '' && Number.isFinite(n) ? n : fallback) as T
  }
  if (typeof fallback === 'boolean') return (s === 'true' ? true : s === 'false' ? false : fallback) as T
  return s as T
}

// Writes in the same tick merge into one replace; separate replaces would each start from the stale route.query and lose all but the last.
let pending: Record<string, unknown> | null = null

/** Typed state kept in `route.query`; writes use `router.replace`; the default value is omitted from the URL. */
export function useQueryState<T extends Scalar>(key: string, fallback: T): WritableComputedRef<T> {
  const route = useRoute()
  const router = useRouter()
  return computed<T>({
    get: () => parseQueryValue(route.query[key], fallback),
    set: (v) => {
      if (!pending) {
        pending = { ...route.query }
        queueMicrotask(() => { const q = pending; pending = null; router.replace({ query: q as Record<string, string> }) })
      }
      pending = Object.fromEntries(Object.entries(pending).filter(([k]) => k !== key))
      if (v !== fallback) pending[key] = String(v)
    },
  })
}
