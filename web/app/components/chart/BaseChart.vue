<script setup lang="ts">
type Row = Record<string, unknown>
const props = withDefaults(defineProps<{
  option: Record<string, unknown>
  ariaLabel: string
  rows: Row[]
  columns: string[]
  filename?: string
  height?: string
}>(), { filename: 'winterload.csv', height: '24rem' })

const emit = defineEmits<{ 'point-click': [p: { seriesName: string, dataIndex: number, value: unknown, name: string }] }>()
const clickable = !!getCurrentInstance()?.vnode.props?.onPointClick
function onClick(p: { seriesName: string, dataIndex: number, value: unknown, name: string }) {
  emit('point-click', { seriesName: p.seriesName, dataIndex: p.dataIndex, value: p.value, name: p.name })
}
const { t } = useI18n()
const { downloadCsv } = useChartExport()

// Defaults every chart shares: tooltip, zoom slider + inside zoom, image export, legend that toggles series.
const merged = computed(() => ({
  backgroundColor: 'transparent',
  animation: !import.meta.client || !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  tooltip: { trigger: 'axis' },
  legend: { type: 'scroll' },
  toolbox: { feature: { saveAsImage: {} } },
  // Slider in darker.dev colours: square handles, band for the kept range. Tokens are 6-digit hex, so '99' adds alpha.
  dataZoom: [{ type: 'inside', zoomOnMouseWheel: 'ctrl', moveOnMouseWheel: false }, {
    type: 'slider',
    borderColor: seriesColor('--line'),
    fillerColor: `${seriesColor('--band')}99`,
    handleIcon: 'path://M0,0H8V32H0Z',
    handleStyle: { color: seriesColor('--bg'), borderColor: seriesColor('--muted') },
    moveHandleStyle: { color: seriesColor('--line') },
    dataBackground: { lineStyle: { color: seriesColor('--muted') }, areaStyle: { color: seriesColor('--surface') } },
    selectedDataBackground: { lineStyle: { color: seriesColor('champion') }, areaStyle: { color: seriesColor('--band') } },
    textStyle: { color: seriesColor('--muted') },
    emphasis: { handleStyle: { borderColor: seriesColor('--fg') }, moveHandleStyle: { color: seriesColor('--muted') } },
  }],
  ...props.option,
  ...(clickable ? { cursor: 'pointer' } : {}),
}))
</script>

<template>
  <figure class="relative m-0 overflow-hidden">
    <ClientOnly>
      <ChartEChart :option="merged" :aria-label="ariaLabel" :height="height" @click="(p) => onClick(p as Parameters<typeof onClick>[0])" />
      <template #fallback>
        <UiSkeleton class="w-full" :style="{ height }" />
      </template>
    </ClientOnly>
    <table class="sr-only">
      <caption>{{ ariaLabel }}</caption>
      <thead><tr><th v-for="c in columns" :key="c" scope="col">{{ c }}</th></tr></thead>
      <tbody>
        <tr v-for="(r, i) in rows" :key="i"><td v-for="c in columns" :key="c">{{ r[c] }}</td></tr>
      </tbody>
    </table>
    <figcaption class="mt-2">
      <UiButton variant="secondary" size="sm" @click="downloadCsv(filename, rows, columns)">
        <Icon name="lucide:download" size="16" aria-hidden="true" />{{ t('chart.downloadCsv') }}
      </UiButton>
    </figcaption>
  </figure>
</template>
