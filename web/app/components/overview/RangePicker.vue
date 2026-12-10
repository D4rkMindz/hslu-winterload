<script setup lang="ts">
const props = defineProps<{ start: string, end: string, error: DateRangeError | null }>()
const emit = defineEmits<{ range: [start: string, end: string], preset: [days: number] }>()
const { t } = useI18n()
const tomorrow = zurichDay(1)
const sId = useId()
const eId = useId()
const errId = useId()
</script>

<template>
  <div class="flex flex-wrap items-end gap-4">
    <div class="flex flex-col gap-1">
      <label :for="sId" class="text-sm font-medium">{{ t('pages.range.start') }}</label>
      <input
        :id="sId" type="date" :value="props.start" :min="FIRST_OVERVIEW_DAY" :max="tomorrow"
        :aria-invalid="!!props.error" :aria-describedby="props.error ? errId : undefined"
        class="min-h-11 rounded-md border border-line bg-bg px-3"
        @change="emit('range', ($event.target as HTMLInputElement).value, props.end)"
      >
    </div>
    <div class="flex flex-col gap-1">
      <label :for="eId" class="text-sm font-medium">{{ t('pages.range.end') }}</label>
      <input
        :id="eId" type="date" :value="props.end" :min="FIRST_OVERVIEW_DAY" :max="tomorrow"
        :aria-invalid="!!props.error" :aria-describedby="props.error ? errId : undefined"
        class="min-h-11 rounded-md border border-line bg-bg px-3"
        @change="emit('range', props.start, ($event.target as HTMLInputElement).value)"
      >
    </div>
    <div class="flex gap-2" role="group" :aria-label="t('pages.range.presets')">
      <UiButton v-for="n in [7, 30, 92]" :key="n" variant="secondary" size="md" @click="emit('preset', n)">
        {{ t('pages.range.days', { n }) }}
      </UiButton>
    </div>
    <UiCallout v-if="props.error" :id="errId" variant="error" class="w-full">
      {{ t(`pages.range.error.${props.error}`, { min: FIRST_OVERVIEW_DAY, max: tomorrow, n: MAX_RANGE_DAYS }) }}
    </UiCallout>
  </div>
</template>
