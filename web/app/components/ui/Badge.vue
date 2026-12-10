<script setup lang="ts">
import { cva } from 'class-variance-authority'

const badge = cva('inline-flex items-center gap-1.5 text-sm before:size-2 before:shrink-0', {
  variants: {
    variant: {
      neutral: 'text-muted before:bg-muted',
      success: 'text-fg before:bg-ok',
      warning: 'text-fg before:bg-warn',
      danger: 'text-fg before:bg-err',
    },
  },
  defaultVariants: { variant: 'neutral' },
})
const props = defineProps<{ variant?: 'neutral' | 'success' | 'warning' | 'danger' }>()
</script>

<template>
  <span :class="badge({ variant: props.variant })"><slot /></span>
</template>
