<script setup lang="ts">
// darker.dev's three-state toggle: system, light, dark. The head script in app.vue applies the stored choice before paint.
type Pref = 'system' | 'light' | 'dark'
const { t } = useI18n()
const order: Pref[] = ['system', 'light', 'dark']
const pref = ref<Pref>('system')
const dark = ref(false)
const label = computed(() => t(`theme.${pref.value}`))

onMounted(() => {
  const stored = localStorage.getItem('theme')
  pref.value = stored === 'light' || stored === 'dark' ? stored : 'system'
  dark.value = document.documentElement.classList.contains('dark')
})

// shortcut: 'system' is read when chosen and on load, not live on an OS switch; add a matchMedia listener if that matters.
function apply(next: Pref) {
  pref.value = next
  if (next === 'system') localStorage.removeItem('theme')
  else localStorage.setItem('theme', next)
  dark.value = next === 'dark' || (next === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark.value)
}

function cycle(e: MouseEvent) {
  const next = order[(order.indexOf(pref.value) + 1) % order.length] ?? 'system'
  const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } }
  if (!doc.startViewTransition || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    apply(next)
    return
  }
  // Circular reveal of the new theme from the click point.
  const x = e.clientX || window.innerWidth - 40
  const y = e.clientY || 32
  const r = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y))
  doc.startViewTransition(() => apply(next)).ready.then(() => {
    document.documentElement.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] },
      { duration: 700, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', pseudoElement: '::view-transition-new(root)' },
    )
  })
}
</script>

<template>
  <button
    type="button"
    class="group inline-flex min-h-11 w-14 items-center justify-center"
    :aria-label="`${t('theme.toggle')} (${label})`"
    :title="label"
    @click="cycle"
  >
    <span class="relative block size-4 border border-fg transition-transform duration-320 ease-out-expo group-hover:rotate-90" aria-hidden="true">
      <span
        class="absolute inset-0 bg-fg transition-[clip-path] duration-320 ease-out-expo"
        :style="{ clipPath: pref === 'system' ? 'polygon(0 0, 100% 100%, 0 100%)' : dark ? 'inset(0 0 0 0)' : 'inset(0 0 0 100%)' }"
      />
    </span>
  </button>
</template>
