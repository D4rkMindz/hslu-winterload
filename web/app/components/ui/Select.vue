<script setup lang="ts">
defineProps<{ label: string; options: { value: string | number; label: string }[] }>()
const model = defineModel<string | number>({ required: true })
const id = useId()
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="text-sm font-medium">{{ label }}</label>
    <select :id="id" v-model="model" class="min-h-11 rounded-md border border-line bg-bg px-3 text-fg">
      <option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option>
    </select>
  </div>
</template>
