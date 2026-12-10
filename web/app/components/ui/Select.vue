<script setup lang="ts">
defineProps<{ label: string; options: { value: string | number; label: string }[] }>()
const model = defineModel<string | number>({ required: true })
const id = useId()
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="text-sm text-muted">{{ label }}</label>
    <select :id="id" v-model="model" class="min-h-11 border-0 border-b border-fg/30 bg-transparent px-0 pr-6 text-fg transition-colors duration-180 focus:border-primary">
      <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
    </select>
  </div>
</template>
