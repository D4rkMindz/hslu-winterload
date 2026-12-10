<script setup lang="ts">
const { t } = useI18n()
const { temp, cloud, rad, holiday } = useScenario()
const local = reactive({ temp: temp.value, cloud: cloud.value, rad: rad.value, holiday: holiday.value })
const controls = [
  { key: 'temp', min: -10, max: 10, step: 0.5, unit: ' °C' },
  { key: 'cloud', min: 0, max: 200, step: 5, unit: ' %' },
  { key: 'rad', min: 0, max: 200, step: 5, unit: ' %' },
] as const

let timer: ReturnType<typeof setTimeout> | undefined
watch(local, (v) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    const raw = { ...v, temp: Number(v.temp), cloud: Number(v.cloud), rad: Number(v.rad) }
    const ok = (n: number) => Number.isFinite(n)
    const c = clampScenario(raw)
    if (ok(raw.temp)) temp.value = c.temp
    if (ok(raw.cloud)) cloud.value = c.cloud
    if (ok(raw.rad)) rad.value = c.rad
    holiday.value = v.holiday
  }, 300)
}, { deep: true })
onBeforeUnmount(() => clearTimeout(timer))

function reset() { Object.assign(local, { temp: 0, cloud: 100, rad: 100, holiday: 'stored' }) }
</script>

<template>
  <UiCard :title="t('pages.forecast.scenario.title')">
    <p class="mb-3 text-sm text-muted">{{ t('pages.forecast.scenario.hint') }}</p>
    <div class="grid gap-4 md:grid-cols-3">
      <div v-for="c in controls" :key="c.key" class="flex items-end gap-2">
        <UiSlider v-model="local[c.key]" class="flex-1" :label="t(`pages.forecast.scenario.${c.key}`)" :min="c.min" :max="c.max" :step="c.step" :unit="c.unit" />
        <input
          v-model.number="local[c.key]" type="number" :min="c.min" :max="c.max" :step="c.step"
          :aria-label="t('pages.forecast.scenario.numeric', { name: t(`pages.forecast.scenario.${c.key}`) })"
          class="min-h-11 w-20 rounded-md border border-line bg-bg px-2 font-mono"
        >
      </div>
    </div>
    <fieldset class="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2">
      <legend class="mb-1 text-sm font-medium">{{ t('pages.forecast.scenario.holiday') }}</legend>
      <label v-for="h in ['stored', 'none', 'full']" :key="h" class="inline-flex min-h-11 items-center gap-2">
        <input v-model="local.holiday" type="radio" name="holiday" :value="h" class="size-5 accent-primary">
        {{ t(`pages.forecast.scenario.holidays.${h}`) }}
      </label>
      <UiButton variant="secondary" @click="reset">{{ t('pages.forecast.scenario.reset') }}</UiButton>
    </fieldset>
  </UiCard>
</template>
