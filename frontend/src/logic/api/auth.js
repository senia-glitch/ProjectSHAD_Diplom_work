// Эндпойнты аутентификации. Ходят без токена и без ретраев (§6.3).
import { apiFetch } from './client.js'

export function postLogin({ username, password }) {
  return apiFetch('/api/v1/auth/login', {
    method: 'POST',
    body: { username, password },
    auth: false,
    retry: false,
  })
}

export function postRefresh({ refreshToken }) {
  return apiFetch('/api/v1/auth/refresh', {
    method: 'POST',
    body: { refresh_token: refreshToken },
    auth: false,
    retry: false,
  })
}

export function postLogout({ refreshToken }) {
  return apiFetch('/api/v1/auth/logout', {
    method: 'POST',
    body: { refresh_token: refreshToken },
    auth: false,
    retry: false,
  })
}

// Вход владельца по ключу (/admin/login).
export function postAdminKey({ key }) {
  return apiFetch('/api/v1/auth/admin-key', { method: 'POST', body: { key }, auth: false, retry: false })
}

// Восстановление пароля по почте (без входа).
export const getPasswordResetInfo = () =>
  apiFetch('/api/v1/auth/password-reset', { auth: false })
export const postPasswordResetRequest = (login) =>
  apiFetch('/api/v1/auth/password-reset/request', { method: 'POST', body: { login }, auth: false, retry: false })
export const postPasswordResetConfirm = (token, newPassword) =>
  apiFetch('/api/v1/auth/password-reset/confirm', {
    method: 'POST', body: { token, new_password: newPassword }, auth: false, retry: false,
  })
