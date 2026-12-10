<script setup lang="ts">
import { cva } from 'class-variance-authority'

const callout = cva('relative bg-surface py-4 pl-9 pr-4 text-sm before:absolute before:left-4 before:top-[1.4rem] before:size-2', {
  variants: { variant: { info: 'before:bg-data', warning: 'before:bg-warn', error: 'before:bg-err' } },
  defaultVariants: { variant: 'info' },
})
const props = defineProps<{ variant?: 'info' | 'warning' | 'error' }>()
</script>

<template>
  <div :class="callout({ variant: props.variant })" :role="props.variant === 'error' ? 'alert' : 'status'">
    <slot />
  </div>
</template>
