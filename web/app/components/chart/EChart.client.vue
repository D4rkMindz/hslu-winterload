<script setup lang="ts">
// Client-only (.client suffix): echarts never loads during SSR.
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, BarChart, HeatmapChart } from 'echarts/charts'
import {
  GridComponent, TooltipComponent, MarkLineComponent, MarkAreaComponent, MarkPointComponent, DataZoomComponent, LegendComponent, VisualMapComponent, ToolboxComponent,
} from 'echarts/components'
import VChart, { THEME_KEY } from 'vue-echarts'

use([
  LineChart, BarChart, HeatmapChart, GridComponent, TooltipComponent, DataZoomComponent,
  LegendComponent, VisualMapComponent, ToolboxComponent, MarkLineComponent, MarkAreaComponent, MarkPointComponent, CanvasRenderer,
])

defineProps<{ option: Record<string, unknown>, ariaLabel: string, height: string }>()
defineEmits<{ click: [params: unknown], mouseover: [params: unknown] }>()
const dark = ref(false)
// Theme from the CSS vars so axes, labels and tooltips follow the tokens.
const css = (v: string) => (import.meta.client ? getComputedStyle(document.documentElement).getPropertyValue(v).trim() : '')
const theme = () => {
  void dark.value
  const muted = css('--muted'), line = css('--line'), fg = css('--fg'), bg = css('--surface')
  const axis = { axisLine: { lineStyle: { color: line } }, axisTick: { lineStyle: { color: line } }, axisLabel: { color: muted }, splitLine: { lineStyle: { color: line } }, nameTextStyle: { color: muted } }
  return {
    textStyle: { fontFamily: '"Fira Sans", sans-serif', color: muted },
    legend: { textStyle: { color: fg } },
    // Tooltip floats like darker.dev's consent bar: a plane with the float shadow, no outline.
    tooltip: { backgroundColor: bg, borderWidth: 0, borderRadius: 0, textStyle: { color: fg }, extraCssText: 'box-shadow:0 12px 40px -12px rgb(11 15 19 / 0.35);border-radius:0' },
    toolbox: { iconStyle: { borderColor: muted }, emphasis: { iconStyle: { borderColor: fg } } },
    categoryAxis: axis, valueAxis: axis, timeAxis: axis, logAxis: axis,
  }
}
provide(THEME_KEY, theme)

onMounted(() => {
  const el = document.documentElement
  const sync = () => { dark.value = el.classList.contains('dark'); themeTick.value++ }
  sync()
  const mo = new MutationObserver(sync)
  mo.observe(el, { attributes: true, attributeFilter: ['class'] })
  onBeforeUnmount(() => mo.disconnect())
})
</script>

<template>
  <VChart :option="option" autoresize :aria-label="ariaLabel" role="img" :style="{ height }" @click="$emit('click', $event)" @mouseover="$emit('mouseover', $event)" />
</template>
