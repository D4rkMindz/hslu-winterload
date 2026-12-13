<script setup lang="ts">
const { t, locale } = useI18n()
const day = ref(zurichDay(1))
const temp = ref(0)
const applied = ref(0) // debounced slider value that drives the fetch
let timer: ReturnType<typeof setTimeout>
watch(temp, (v) => { clearTimeout(timer); timer = setTimeout(() => { applied.value = v }, 300) })
onBeforeUnmount(() => clearTimeout(timer))

const base = useForecast(day, ref({ temp: 0, cloud: 100, rad: 100, holiday: 'stored' }))
const what = useForecast(day, computed(() => ({ temp: applied.value, cloud: 100, rad: 100, holiday: 'stored' })))
const peak = (f: Forecast | null | undefined) => {
  const v = (f?.hours ?? []).filter(h => !h.skipped && h.champion != null).map(h => h.champion as number)
  return v.length ? Math.max(...v) : null
}
const pk = computed(() => peak(applied.value === 0 ? base.data.value : (what.data.value ?? base.data.value)))
const delta = computed(() => applied.value === 0 ? null : scenarioDelta(base.data.value, what.data.value)?.peakMw ?? null)
const dText = computed(() => delta.value == null ? '' : ` (Δ ${delta.value >= 0 ? '+' : '−'}${new Intl.NumberFormat(locale.value, { maximumFractionDigits: 0 }).format(Math.abs(delta.value))} MW)`)
const busy = computed(() => what.pending.value || temp.value !== applied.value)
const loadingPeak = computed(() => base.status.value === 'idle' || base.status.value === 'pending')
</script>

<template>
  <div class="mt-6 max-w-prose bg-surface p-4 md:p-6">
    <UiSlider v-model="temp" :label="t('story.whatIf.label')" :min="-10" :max="10" :step="0.5" unit=" °C" />
    <p class="mt-3 transition-opacity duration-150" :class="{ 'opacity-60': busy }" aria-live="polite" :aria-busy="busy">
      {{ t('story.whatIf.peak') }}: <UiSkeleton v-if="loadingPeak" inline class="h-5 w-24" /><span v-else class="font-semibold tabular-nums text-data-text">{{ formatMw(pk, locale) }}{{ dText }}</span>
    </p>
    <ModelLinks class="mt-2" :model-id="base.data.value?.model_id" />
    <NuxtLink :to="forecastLink(day, { temp: applied })" class="group mt-2 inline-flex min-h-11 items-center gap-2 font-medium"><span class="link-draw">{{ t('story.whatIf.open') }}</span><span aria-hidden="true" class="transition-transform duration-320 ease-out-expo group-hover:translate-x-1">→</span></NuxtLink>
  </div>
</template>
