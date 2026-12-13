<script setup lang="ts">
// inline: a value still loading inside a line of text, instead of a block.
defineProps<{ inline?: boolean }>()
</script>

<template>
  <span class="animate-pulse bg-surface" :class="inline ? 'inline-block align-middle' : 'block'" aria-hidden="true" />
</template>
