import type { Binding, BindingSettings, ModelOperation } from '../identity/api'
import type { Message } from '../shared/locale'

export const operationLabels: Record<ModelOperation, Message> = {
  chat: 'operationChat', dense_embedding: 'operationDense', learned_sparse_embedding: 'operationSparse', rerank: 'operationRerank',
}
export const adapterLabels: Record<string, string> = {
  'openai-compatible-chat-completions': 'OpenAI Chat Completions', 'anthropic-messages': 'Anthropic Messages',
  'openai-compatible-embeddings': 'OpenAI Embeddings', 'tei-embed-sparse': 'TEI Embed Sparse', 'cohere-v2-rerank': 'Cohere v2 Rerank', 'tei-native-rerank': 'Native TEI Rerank',
}
type Setting = { key: string; label: Message; initial?: string | boolean; optional?: boolean;
  max?: number; choices?: readonly [string, Message][]; length?: number }
const preprocessing: Setting = { key: 'preprocessing', label: 'bindingPreprocessing', optional: true, length: 256 }
export const settingsFields: Record<ModelOperation, Setting[]> = {
  chat: [
    { key: 'max_output_tokens', label: 'bindingOutputTokens', initial: '1024', max: 32768 },
    { key: 'context_tokens', label: 'bindingContextTokens', optional: true, max: Number.MAX_SAFE_INTEGER },
    { key: 'vision', label: 'bindingVision', initial: false }, { key: 'tool_calls', label: 'bindingTools', initial: false },
  ],
  dense_embedding: [
    { key: 'dimension', optional: true, label: 'bindingDimension', max: 8192 }, preprocessing,
    { key: 'metric', optional: true, label: 'bindingMetric', choices: [['cosine', 'bindingCosine'], ['dot', 'bindingDot'], ['euclidean', 'bindingEuclidean']] },
    { key: 'normalization', optional: true, label: 'bindingNormalization', choices: [['none', 'bindingNoNormalization'], ['unit', 'bindingUnit']] },
    { key: 'query_prefix', label: 'bindingQueryPrefix', length: 256, initial: '' },
    { key: 'document_prefix', label: 'bindingDocumentPrefix', length: 256, initial: '' },
    { key: 'send_dimensions', label: 'bindingSendDimensions', initial: false },
  ],
  learned_sparse_embedding: [
    { key: 'encoding', optional: true, label: 'bindingEncoding', length: 256 }, preprocessing,
    { key: 'vocabulary_size', optional: true, label: 'bindingVocabulary', max: 2 ** 32 },
    { key: 'query_prompt', label: 'bindingQueryPrompt', optional: true, length: 64 },
    { key: 'document_prompt', label: 'bindingDocumentPrompt', optional: true, length: 64 },
  ],
  rerank: [
    { key: 'top_n', label: 'bindingTop', max: 32, initial: '5' },
    { key: 'max_tokens_per_doc', label: 'bindingDocTokens', optional: true, max: Number.MAX_SAFE_INTEGER },
  ],
}

export function settingValue(binding: Binding, key: string) {
  const { space, ...settings } = binding.settings
  return settings[key] ?? (space && typeof space === 'object' ? space[key] : undefined)
}
export function settingDraft(operation: ModelOperation, binding?: Binding): Record<string, string | boolean> {
  return Object.fromEntries(settingsFields[operation].map(({ key, initial }) => {
    const saved = binding?.operation === operation ? settingValue(binding, key) : undefined
    return [key, typeof saved === 'boolean' ? saved : saved != null ? String(saved) : initial ?? '']
  }))
}
export function parseSettings(operation: ModelOperation, draft: Record<string, string | boolean>, errors: Record<string, Message>): BindingSettings {
  const values: Record<string, string | number | boolean | null> = {}
  for (const field of settingsFields[operation]) {
    const value = draft[field.key]
    if (typeof value === 'boolean') values[field.key] = value
    else if (!value && field.optional) values[field.key] = null
    else if (field.max) {
      if (!/^[0-9]+$/.test(value) || Number(value) < 1 || Number(value) > field.max) errors[field.key] = 'modelPositiveInteger'
      values[field.key] = Number(value)
    } else {
      if ((!value.trim() && field.initial !== '') || field.length && Array.from(value).length > field.length ||
          (['encoding', 'preprocessing'].includes(field.key) && (value !== value.trim() || /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u.test(value))) ||
          (field.key.endsWith('_prompt') && !/^[a-zA-Z_][a-zA-Z0-9_-]{0,63}$/.test(value))) errors[field.key] = 'modelFieldInvalid'
      values[field.key] = value
    }
  }
  if (operation === 'chat' && values.context_tokens !== null && Number(values.max_output_tokens) > Number(values.context_tokens)) {
    errors.max_output_tokens = 'bindingOutputExceedsContext'
  }
  if (operation === 'dense_embedding') {
    const { send_dimensions, ...space } = values
    if (send_dimensions && space.dimension === null) errors.dimension = 'bindingDimensionRequiredForRequest'
    return { send_dimensions, space: { dimension: space.dimension as number | null,
      preprocessing: space.preprocessing as string | null, metric: space.metric as string | null,
      normalization: space.normalization as string | null, query_prefix: String(space.query_prefix),
      document_prefix: String(space.document_prefix) } }
  }
  return values
}
