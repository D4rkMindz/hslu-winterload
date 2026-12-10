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

/** Typed state kept in `route.query`; writes use `router.replace`; the default value is omitted from the URL. */
export function useQueryState<T extends Scalar>(key: string, fallback: T): WritableComputedRef<T> {
  const route = useRoute()
  const router = useRouter()
  return computed<T>({
    get: () => parseQueryValue(route.query[key], fallback),
    set: (v) => {
      const query = Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== key))
      if (v !== fallback) query[key] = String(v)
      router.replace({ query })
    },
  })
}
