<script setup lang="ts">
// Client-only (.client suffix): echarts never loads during SSR.
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, BarChart, HeatmapChart } from 'echarts/charts'
import {
  GridComponent, TooltipComponent, DataZoomComponent, LegendComponent, VisualMapComponent, ToolboxComponent,
} from 'echarts/components'
import VChart, { THEME_KEY } from 'vue-echarts'

use([
  LineChart, BarChart, HeatmapChart, GridComponent, TooltipComponent, DataZoomComponent,
  LegendComponent, VisualMapComponent, ToolboxComponent, CanvasRenderer,
])

defineProps<{ option: Record<string, unknown>, ariaLabel: string, height: string }>()
const dark = ref(false)
provide(THEME_KEY, () => (dark.value ? 'dark' : 'light'))

onMounted(() => {
  const el = document.documentElement
  const sync = () => { dark.value = el.classList.contains('dark') }
  sync()
  const mo = new MutationObserver(sync)
  mo.observe(el, { attributes: true, attributeFilter: ['class'] })
  onBeforeUnmount(() => mo.disconnect())
})
</script>

<template>
  <VChart :option="option" autoresize :aria-label="ariaLabel" role="img" :style="{ height }" />
</template>
