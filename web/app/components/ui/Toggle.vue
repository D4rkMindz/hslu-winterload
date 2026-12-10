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
      class="relative inline-flex h-7 w-12 shrink-0 items-center border border-fg transition-colors duration-180"
      :class="model ? 'bg-fg' : 'bg-transparent'"
      @click="model = !model"
    >
      <span
        class="inline-block size-5 transition-transform duration-320 ease-out-expo"
        :class="model ? 'translate-x-6 bg-bg' : 'translate-x-1 bg-fg'"
      />
    </button>
    <label :for="id" class="text-sm">{{ label }}</label>
  </div>
</template>
