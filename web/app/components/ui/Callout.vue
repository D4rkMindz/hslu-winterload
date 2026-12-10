<script setup lang="ts">
import { cva } from 'class-variance-authority'

const callout = cva('rounded-md border-l-4 bg-surface p-3 text-sm', {
  variants: { variant: { info: 'border-primary', warning: 'border-warn', error: 'border-err' } },
  defaultVariants: { variant: 'info' },
})
const props = defineProps<{ variant?: 'info' | 'warning' | 'error' }>()
</script>

<template>
  <div :class="callout({ variant: props.variant })" :role="props.variant === 'error' ? 'alert' : 'status'">
    <slot />
  </div>
</template>
