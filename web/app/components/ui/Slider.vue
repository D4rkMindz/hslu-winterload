<script setup lang="ts">
defineProps<{ label: string; min: number; max: number; step?: number; unit?: string }>()
const model = defineModel<number>({ required: true })
const id = useId()
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="flex justify-between text-sm text-muted">
      <span>{{ label }}</span>
      <output :for="id" class="font-semibold text-fg">{{ model }}{{ unit }}</output>
    </label>
    <input :id="id" v-model.number="model" type="range" :min="min" :max="max" :step="step ?? 1" class="h-11 w-full accent-fg">
  </div>
</template>
