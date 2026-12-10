<script setup lang="ts">
const props = defineProps<{ label: string, modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [day: string] }>()
const { t } = useI18n()
const id = useId()
const errId = useId()
const max = zurichDay(1)
const invalid = ref(false)
function step(delta: number) {
  const d = new Date(`${props.modelValue}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + delta)
  const v = d.toISOString().slice(0, 10)
  if (v < FIRST_FORECAST_DAY || v > max) return
  invalid.value = false
  emit('update:modelValue', v)
}
function onChange(e: Event) {
  const v = (e.target as HTMLInputElement).value
  invalid.value = forecastDayError(v, zurichDay()) !== null
  if (!invalid.value) emit('update:modelValue', v)
}
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="text-sm font-medium">{{ props.label }}</label>
    <div role="group" :aria-label="props.label" class="flex items-center gap-1" @keydown.left="step(-1)" @keydown.right="step(1)">
    <button
      type="button" class="inline-flex size-11 items-center justify-center bg-surface transition-colors duration-180 hover:bg-sunken disabled:opacity-50"
      :aria-label="t('dayStep.prev')" :disabled="props.modelValue <= FIRST_FORECAST_DAY" @click="step(-1)"
    >
      <Icon name="lucide:chevron-left" size="18" aria-hidden="true" />
    </button>
    <input
      :id="id" type="date" :value="props.modelValue" :min="FIRST_FORECAST_DAY" :max="max"
      :aria-invalid="invalid" :aria-describedby="invalid ? errId : undefined"
      class="min-h-11 border-0 border-b border-fg/30 bg-transparent px-0 transition-colors duration-180 focus:border-primary" @change="onChange"
    >
    <button
      type="button" class="inline-flex size-11 items-center justify-center bg-surface transition-colors duration-180 hover:bg-sunken disabled:opacity-50"
      :aria-label="t('dayStep.next')" :disabled="props.modelValue >= max" @click="step(1)"
    >
      <Icon name="lucide:chevron-right" size="18" aria-hidden="true" />
    </button>
    </div>
    <p v-if="invalid" :id="errId" role="alert" class="text-sm text-err">{{ t('pages.forecast.dayError', { min: FIRST_FORECAST_DAY, max }) }}</p>
  </div>
</template>
