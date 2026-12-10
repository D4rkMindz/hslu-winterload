<script setup lang="ts">
// Tab buttons only (roving tabindex, arrow keys); the parent renders the panel with id `panel-<value>`.
const props = defineProps<{ label: string; tabs: { value: string; label: string }[] }>()
const model = defineModel<string>({ required: true })
const id = useId()

function onKey(e: KeyboardEvent, i: number) {
  const n = props.tabs.length
  const next = e.key === 'ArrowRight' ? (i + 1) % n : e.key === 'ArrowLeft' ? (i + n - 1) % n : -1
  if (next < 0) return
  e.preventDefault()
  model.value = props.tabs[next]!.value
  document.getElementById(`${id}-${props.tabs[next]!.value}`)?.focus()
}
</script>

<template>
  <div role="tablist" :aria-label="label" class="inline-flex gap-1 rounded-md border border-line p-1">
    <button
      v-for="(t, i) in tabs"
      :id="`${id}-${t.value}`"
      :key="t.value"
      type="button"
      role="tab"
      :aria-selected="model === t.value"
      :aria-controls="`panel-${t.value}`"
      :tabindex="model === t.value ? 0 : -1"
      class="min-h-9 rounded px-3 text-sm font-medium"
      :class="model === t.value ? 'bg-primary text-primary-fg' : 'text-fg hover:bg-surface'"
      @click="model = t.value"
      @keydown="onKey($event, i)"
    >
      {{ t.label }}
    </button>
  </div>
</template>
