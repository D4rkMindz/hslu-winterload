<script setup lang="ts">
import { cva } from 'class-variance-authority'

const button = cva(
  'inline-flex items-center justify-center gap-3 font-medium transition-colors duration-180 disabled:cursor-not-allowed disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-fg hover:bg-primary-hover',
        secondary: 'bg-surface text-fg hover:bg-sunken',
        ghost: 'text-fg hover:bg-surface',
      },
      size: { sm: 'min-h-9 px-3 text-sm', md: 'min-h-12 px-6 py-3.5 text-[0.9375rem]' },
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
