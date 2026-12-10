<script setup lang="ts">
import { cva } from 'class-variance-authority'

const button = cva(
  'inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-fg hover:opacity-90',
        secondary: 'border border-line bg-surface text-fg hover:border-fg',
        ghost: 'text-fg hover:bg-surface',
      },
      size: { sm: 'min-h-9 px-3 text-sm', md: 'min-h-11 px-4 text-base' },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)
type Props = { variant?: 'primary' | 'secondary' | 'ghost'; size?: 'sm' | 'md'; type?: 'button' | 'submit'; disabled?: boolean }
const props = withDefaults(defineProps<Props>(), { variant: 'primary', size: 'md', type: 'button', disabled: false })
</script>

<template>
  <button :type="props.type" :disabled="props.disabled" :class="button({ variant: props.variant, size: props.size })">
    <slot />
  </button>
</template>
