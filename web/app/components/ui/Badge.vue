<script setup lang="ts">
import { cva } from 'class-variance-authority'

const badge = cva('inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium', {
  variants: {
    variant: {
      neutral: 'border-line text-muted',
      success: 'border-ok text-ok',
      warning: 'border-warn text-warn',
      danger: 'border-err text-err',
    },
  },
  defaultVariants: { variant: 'neutral' },
})
const props = defineProps<{ variant?: 'neutral' | 'success' | 'warning' | 'danger' }>()
</script>

<template>
  <span :class="badge({ variant: props.variant })"><slot /></span>
</template>
