<script setup lang="ts">
const { t, locale } = useI18n()
const { data: story, status } = useStory()
const loading = computed(() => status.value === 'idle' || status.value === 'pending')
const s = computed(() => story.value)
const pct = (v: number | null | undefined) => formatPercent(v, locale.value)
const time = (v: string | null | undefined) => formatZurichTime(v, locale.value)
const num = (v: number | null | undefined) => (v == null ? '-' : new Intl.NumberFormat(locale.value).format(v))
const mapeMax = computed(() => Math.max(s.value?.mape_7d?.champion ?? 0, s.value?.mape_7d?.baseline ?? 0))
const steps = ['kestra', 'feast', 'lightgbm', 'mlflow', 'bigquery'] as const
const sections = [
  { id: 'question', to: '/overview' }, { id: 'data', to: '/overview' }, { id: 'pipeline', to: '/runs' },
  { id: 'model', to: '/model' }, { id: 'results', to: '/forecast' }, { id: 'drift', to: '/model' },
] as const
const ok = computed(() => ({
  question: !!s.value?.load, data: !!s.value?.load, pipeline: s.value?.forecast_runs_30d != null,
  model: !!s.value?.model, results: !!s.value?.mape_7d, drift: !!s.value?.drift,
}))
</script>

<template>
  <div>
    <h1 class="text-display mt-8 md:mt-14">{{ t('story.title') }}</h1>
    <p class="text-lead mt-4 max-w-prose text-muted">{{ t('story.lead') }}</p>
    <a href="#results" class="mt-3 inline-flex min-h-11 items-center text-accent-text underline">{{ t('story.skip') }}</a>

    <StorySection v-for="sec in sections" :id="sec.id" :key="sec.id" :title="t(`story.${sec.id}.title`)" :to="sec.to" :link-text="t(`story.${sec.id}.link`)" :ok="loading || ok[sec.id]">
      <template #text>
        <p v-for="n in 3" :key="n">{{ t(`story.${sec.id}.p${n}`) }}</p>
      </template>

      <template v-if="sec.id === 'question'">
        <StoryStat :loading="loading" :label="t('story.question.newest', { time: time(s?.load?.newest_hour) })" :value="formatMw(s?.load?.newest_mw, locale)" :to="overviewLink(zurichDay(-6), zurichDay(0))" />
      </template>

      <template v-else-if="sec.id === 'data'">
        <ul class="mb-3 flex flex-wrap gap-x-4 gap-y-1">
          <li v-for="w in ['temperature_2m', 'cloud_cover', 'shortwave_radiation']" :key="w" class="font-mono text-[0.8125rem]">{{ w }}</li>
        </ul>
        <StoryStat :loading="loading" :label="t('story.data.newest')" :value="time(s?.load?.newest_hour)" />
      </template>

      <template v-else-if="sec.id === 'pipeline'">
        <ol class="mb-3 flex flex-wrap items-center gap-2">
          <li v-for="(st, i) in steps" :key="st" class="flex items-center gap-2">
            <span class="bg-surface px-3 py-2 text-sm">{{ t(`story.pipeline.steps.${st}`) }}</span>
            <Icon v-if="i < steps.length - 1" name="lucide:arrow-right" aria-hidden="true" />
          </li>
        </ol>
        <StoryStat :loading="loading" :label="t('story.pipeline.runs')" :value="num(s?.forecast_runs_30d)" :to="runsLink(zurichDay(-29), zurichDay(0))" />
      </template>

      <template v-else-if="sec.id === 'model'">
        <div class="flex flex-wrap gap-3">
          <StoryStat :loading="loading" :label="t('story.model.id')" :value="s?.model?.model_id ?? '-'" />
          <StoryStat :loading="loading" :label="t('story.model.holdout')" :value="pct(s?.model?.holdout_mape)" :to="modelLink()" />
          <StoryStat :loading="loading" :label="t('story.model.promoted')" :value="time(s?.model?.promoted_at)" />
        </div>
        <StoryWhatIf />
      </template>

      <template v-else-if="sec.id === 'results'">
        <StoryBars
:loading="loading"
          :max="mapeMax"
          :to="overviewLink(zurichDay(-6), zurichDay(0), ['champion', 'baseline'])"
          :items="[
            { label: t('story.results.champion'), value: s?.mape_7d?.champion ?? null, text: pct(s?.mape_7d?.champion), color: '--chart-champion' },
            { label: t('story.results.baseline'), value: s?.mape_7d?.baseline ?? null, text: pct(s?.mape_7d?.baseline), color: '--chart-baseline' },
          ]"
        />
      </template>

      <template v-else>
        <StoryBars
:loading="loading"
          :to="modelLink()"
          :max="Math.max(s?.drift?.drift_share ?? 0, s?.drift?.threshold_share ?? 0)"
          :items="[
            { label: t('story.drift.share'), value: s?.drift?.drift_share ?? null, text: pct(s?.drift?.drift_share), color: '--chart-error' },
            { label: t('story.drift.threshold'), value: s?.drift?.threshold_share ?? null, text: pct(s?.drift?.threshold_share), color: '--chart-5' },
          ]"
        />
        <p class="mt-2 text-sm text-muted">{{ t('story.drift.at', { time: time(s?.drift?.started_at) }) }}</p>
      </template>
    </StorySection>
    <StoryNext />
  </div>
</template>
