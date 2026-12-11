// Согласие на обработку персональных данных (152-ФЗ): ученик и репетитор подтверждают
// действующую редакцию политики. Состояние общее для всех страниц; проверка — раз на пользователя.
import { ref } from 'vue'
import { acceptConsent, loadConsentStatus, onConsentRequired } from '../../logic/actions/index.js'

const CONSENT_ROLES = new Set(['student', 'tutor'])
const status = ref(null)
const checkedFor = ref(null)
const busy = ref(false)
const error = ref('')

async function refresh() {
  status.value = await loadConsentStatus()
}

// Сервер ответил «нужно согласие» (код 4033): перечитать статус и показать окно.
let pendingRecheck = null
onConsentRequired(() => {
  if (pendingRecheck || !checkedFor.value) return
  pendingRecheck = refresh().catch(() => {}).finally(() => { pendingRecheck = null })
})

export function useConsent() {
  async function check(userId, role) {
    if (!userId || !CONSENT_ROLES.has(role)) {
      status.value = null
      checkedFor.value = null
      return
    }
    if (checkedFor.value === userId) return
    checkedFor.value = userId
    try {
      await refresh()
    } catch {
      // Сбой проверки не блокирует работу: спросим при следующем входе.
      status.value = null
      checkedFor.value = null
    }
  }

  async function accept() {
    if (!status.value || busy.value) return
    busy.value = true
    error.value = ''
    try {
      status.value = await acceptConsent(status.value.current_version)
    } catch (e) {
      // 409 — пока окно было открыто, вышла новая редакция: показываем актуальную.
      error.value = e.status === 409 ? 'Вышла новая редакция политики — ознакомьтесь с ней и подтвердите снова.'
        : (e.message || 'Не удалось сохранить согласие')
      try { await refresh() } catch { /* оставляем прежнее состояние */ }
    } finally {
      busy.value = false
    }
  }

  return { status, busy, error, check, accept, refresh }
}
