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
  <div role="tablist" :aria-label="label" class="inline-flex border-b border-line">
    <button
      v-for="(t, i) in tabs"
      :id="`${id}-${t.value}`"
      :key="t.value"
      type="button"
      role="tab"
      :aria-selected="model === t.value"
      :aria-controls="`panel-${t.value}`"
      :tabindex="model === t.value ? 0 : -1"
      class="min-h-11 px-4 text-sm transition-colors duration-180"
      :class="model === t.value ? 'text-fg underline decoration-primary decoration-2 underline-offset-[0.45em]' : 'text-muted hover:text-fg'"
      @click="model = t.value"
      @keydown="onKey($event, i)"
    >
      {{ t.label }}
    </button>
  </div>
</template>
