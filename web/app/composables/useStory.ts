import type { Story } from '~~/shared/types/api'

export function useStory() {
  return useFetch<Story>('/api/story', { key: 'story' })
}
