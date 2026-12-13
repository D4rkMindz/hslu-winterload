<script setup lang="ts">
const { t } = useI18n()
const props = defineProps<{ day: string }>()
const { temp, cloud, rad, holiday, scenario } = useScenario()
const { data: forecast } = useForecast(toRef(props, 'day'), scenario)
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

const presets = [
  { key: 'cold', v: { temp: -8 } },
  { key: 'mild', v: { temp: 6 } },
  { key: 'grey', v: { cloud: 180, rad: 40 } },
  { key: 'bright', v: { cloud: 20, rad: 160 } },
  { key: 'holiday', v: { holiday: 'full' } },
  { key: 'reset', v: {} },
].map(p => ({ ...p, v: { ...DEFAULT_SCENARIO, ...p.v } }))
const active = computed(() => presets.find(p => (Object.keys(p.v) as (keyof Scenario)[]).every(k => scenario.value[k] === p.v[k]))?.key)
function apply(v: Scenario) {
  clearTimeout(timer)
  temp.value = v.temp; cloud.value = v.cloud; rad.value = v.rad; holiday.value = v.holiday
  Object.assign(local, v)
}
// URL changes from elsewhere (back button, share link) keep the sliders in step.
watch(scenario, v => Object.assign(local, v))
</script>

<template>
  <UiCard id="scenario" :title="t('pages.forecast.scenario.title')">
    <p class="mb-3 text-sm text-muted">{{ t('pages.forecast.scenario.hint') }}</p>
    <div class="mb-4 flex flex-wrap gap-2" role="group" :aria-label="t('pages.forecast.scenario.presets')">
      <button
        v-for="p in presets" :key="p.key" type="button" :aria-pressed="active === p.key"
        class="min-h-11 bg-surface px-3 text-sm transition-colors duration-180 hover:bg-sunken aria-pressed:bg-band aria-pressed:text-fg"
        @click="apply(p.v)"
      >{{ t(`pages.forecast.scenario.preset.${p.key}`) }}</button>
    </div>
    <div class="grid gap-4 md:grid-cols-3">
      <div v-for="c in controls" :key="c.key" class="flex items-end gap-2">
        <UiSlider v-model="local[c.key]" class="flex-1" :label="t(`pages.forecast.scenario.${c.key}`)" :min="c.min" :max="c.max" :step="c.step" :unit="c.unit" />
        <input
          v-model.number="local[c.key]" type="number" :min="c.min" :max="c.max" :step="c.step"
          :aria-label="t('pages.forecast.scenario.numeric', { name: t(`pages.forecast.scenario.${c.key}`) })"
          class="min-h-11 w-20 border-0 border-b border-fg/30 bg-transparent px-0 tabular-nums transition-colors duration-180 focus:border-primary"
        >
      </div>
    </div>
    <fieldset class="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2">
      <legend class="mb-1 text-sm font-medium">{{ t('pages.forecast.scenario.holiday') }}</legend>
      <label v-for="h in ['stored', 'none', 'full']" :key="h" class="inline-flex min-h-11 items-center gap-2">
        <input v-model="local.holiday" type="radio" name="holiday" :value="h" class="size-5 accent-primary">
        {{ t(`pages.forecast.scenario.holidays.${h}`) }}
      </label>
    </fieldset>
    <ModelLinks class="mt-4" :model-id="forecast?.model_id" />
  </UiCard>
</template>
