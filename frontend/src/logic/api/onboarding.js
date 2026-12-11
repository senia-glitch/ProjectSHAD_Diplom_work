// Онбординг: сценарии-подсказки роли, прогресс пользователя и посты владельца к сценариям.
import { apiFetch } from './client.js'

const V1 = '/api/v1'
export const fetchOnboarding = () => apiFetch(`${V1}/onboarding`)
// state: 'done' | 'dismissed' | null (сбросить прогресс)
export const putOnboardingProgress = (key, state) =>
  apiFetch(`${V1}/onboarding/${encodeURIComponent(key)}`, { method: 'PUT', body: { state: state ?? null } })
export const fetchAdminOnboarding = () => apiFetch(`${V1}/admin/onboarding`)
export const putAdminOnboardingPost = (key, body) =>
  apiFetch(`${V1}/admin/onboarding/${encodeURIComponent(key)}`, { method: 'PUT', body: { body } })
