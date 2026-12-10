<script setup lang="ts">
const props = defineProps<{ label: string, modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [day: string] }>()
const { t } = useI18n()
const id = useId()
const errId = useId()
const max = zurichDay(1)
const invalid = ref(false)
function onChange(e: Event) {
  const v = (e.target as HTMLInputElement).value
  invalid.value = forecastDayError(v, zurichDay()) !== null
  if (!invalid.value) emit('update:modelValue', v)
}
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="text-sm font-medium">{{ props.label }}</label>
    <input
      :id="id" type="date" :value="props.modelValue" :min="FIRST_FORECAST_DAY" :max="max"
      :aria-invalid="invalid" :aria-describedby="invalid ? errId : undefined"
      class="min-h-11 rounded-md border border-line bg-bg px-3" @change="onChange"
    >
    <p v-if="invalid" :id="errId" role="alert" class="text-sm text-err">{{ t('pages.forecast.dayError', { min: FIRST_FORECAST_DAY, max }) }}</p>
  </div>
</template>
