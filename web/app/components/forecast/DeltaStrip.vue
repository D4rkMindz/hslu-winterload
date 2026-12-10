<script setup lang="ts">
const props = defineProps<{ day: string }>()
const { t, locale } = useI18n()
const { scenario } = useScenario()
const { data } = useForecast(toRef(props, 'day'), scenario)
const { data: base } = useForecast(toRef(props, 'day'), computed(() => (isDefaultScenario(scenario.value) ? scenario.value : DEFAULT_SCENARIO)))
const delta = computed(() => scenarioDelta(base.value, data.value))
const sign = (n: number, unit: string) => `${n < 0 ? '−' : '+'}${Math.abs(n).toFixed(1)} ${unit}`
const items = computed(() => !isDefaultScenario(scenario.value) && delta.value && [
  { k: 'peak', v: sign(delta.value.peakMw, 'MW') },
  { k: 'energy', v: sign(delta.value.energyMwh, 'MWh') },
  { k: 'hour', v: formatZurichTime(delta.value.peakTime, locale.value).slice(-5) },
])
</script>

<template>
  <dl v-if="items" class="flex flex-wrap gap-x-8 gap-y-2" aria-live="polite">
    <div v-for="i in items" :key="i.k">
      <dt class="text-sm text-muted">{{ t(`pages.forecast.delta.${i.k}`) }}</dt>
      <dd class="text-lead font-semibold">{{ i.v }}</dd>
    </div>
  </dl>
</template>
