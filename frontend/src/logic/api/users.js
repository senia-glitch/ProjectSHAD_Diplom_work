// Пользователь: регистрация и собственный профиль.
import { apiFetch } from './client.js'

export function postRegister({ role, username, password, fullName, email, timezoneOffset, pdConsent, policyVersion }) {
  return apiFetch('/api/v1/users/register', {
    method: 'POST',
    body: { role, username, password, full_name: fullName, email, timezone_offset: timezoneOffset ?? 0,
      pd_consent: pdConsent === true, pd_policy_version: policyVersion },
    auth: false,
    retry: false,
  })
}

export function getMe() {
  return apiFetch('/api/v1/users/me')
}

export function patchMe(patch) {
  return apiFetch('/api/v1/users/me', { method: 'PATCH', body: patch })
}

// ----- Персональные данные (152-ФЗ) -----
export const getMyConsent = () => apiFetch('/api/v1/users/me/consent')
export const postMyConsent = (version) => apiFetch('/api/v1/users/me/consent', { method: 'POST', body: { version }, retry: false })
export const getMyDataExport = () => apiFetch('/api/v1/users/me/export')
// Смена пароля: сервер проверяет текущий и завершает все сессии (refresh отзывается).
export const postChangePassword = (oldPassword, newPassword) =>
  apiFetch('/api/v1/users/me/change-password', {
    method: 'POST', body: { old_password: oldPassword, new_password: newPassword }, retry: false,
  })
export const postDeleteMe = () => apiFetch('/api/v1/users/me/delete', { method: 'POST', body: {}, retry: false })
