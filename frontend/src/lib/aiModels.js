import { apiRequest, readApiError } from './api'

export async function fetchAIModels() {
  const response = await apiRequest('/ia/models')
  if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível carregar os modelos de IA.'))
  const data = await response.json()
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('A lista de modelos veio em formato inválido.')
  const models = Object.entries(data)
    .filter(([id, details]) => id && details && typeof details === 'object' && typeof details.name === 'string')
    .map(([id, details]) => ({ id, name: details.name, description: details.description || '' }))
  if (models.length === 0) throw new Error('Nenhum modelo gratuito está disponível agora.')
  return models
}
