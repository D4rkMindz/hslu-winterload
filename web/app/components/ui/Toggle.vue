<script setup lang="ts">
defineProps<{ label: string }>()
const model = defineModel<boolean>({ required: true })
const id = useId()
</script>

<template>
  <div class="flex items-center gap-3">
    <button
      :id="id"
      type="button"
      role="switch"
      :aria-checked="model"
      class="relative inline-flex h-7 w-12 shrink-0 items-center rounded-full border border-fg transition-colors"
      :class="model ? 'bg-primary' : 'bg-surface'"
      @click="model = !model"
    >
      <span
        class="inline-block size-5 rounded-full bg-fg transition-transform"
        :class="model ? 'translate-x-6 bg-primary-fg' : 'translate-x-1'"
      />
    </button>
    <label :for="id" class="text-sm font-medium">{{ label }}</label>
  </div>
</template>
