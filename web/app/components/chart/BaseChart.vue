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

const { t } = useI18n()
const { downloadCsv } = useChartExport()

// Defaults every chart shares: tooltip, zoom slider + inside zoom, image export, legend that toggles series.
const merged = computed(() => ({
  backgroundColor: 'transparent',
  animation: !import.meta.client || !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  tooltip: { trigger: 'axis' },
  legend: { type: 'scroll' },
  toolbox: { feature: { saveAsImage: {} } },
  dataZoom: [{ type: 'inside' }, { type: 'slider' }],
  ...props.option,
}))
</script>

<template>
  <figure class="m-0">
    <ClientOnly>
      <ChartEChart :option="merged" :aria-label="ariaLabel" :height="height" />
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
