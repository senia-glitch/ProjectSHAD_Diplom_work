// Онбординг: список сценариев роли с прогрессом и постами владельца; посты — в админ-панели.
import { fetchOnboarding, putOnboardingProgress, fetchAdminOnboarding, putAdminOnboardingPost } from '../api/index.js'

export const loadOnboarding = async () => (await fetchOnboarding()).items || []
export const saveOnboardingProgress = async (key, state) => (await putOnboardingProgress(key, state)).items || []
export const loadAdminOnboarding = async () => (await fetchAdminOnboarding()).items || []
export const saveAdminOnboardingPost = (key, body) => putAdminOnboardingPost(key, body)
