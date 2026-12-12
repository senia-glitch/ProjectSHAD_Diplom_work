<template>
  <MainLayout :is-logged-in="isLoggedIn" :role="role" @logout="handleLogout">
    <div class="tutors-page">
      <div class="page-header">
        <div class="page-title-row">
          <h1 class="page-title">Репетиторы</h1>
          <span class="header-actions">
            <HelpButton block="tutors" tour @tour="showTour = true" />
            <button class="btn btn--pri" data-onb="tutors-add" @click="showAddModal = true">Добавить репетитора</button>
          </span>
        </div>
        <p class="page-desc">Репетиторы и их настройки</p>
        <p v-if="myCode" class="my-code" data-onb="tutors-code">Ваш личный код: <span class="mono">{{ myCode }}</span> — сообщите его репетитору для связи</p>
      </div>
      <GuideOffer block="tutors" />
      <TutorsTour v-if="showTour" @close="showTour = false" />
      <div class="content-grid">
        <div class="list-panel" data-onb="tutors-list">
          <div
            v-for="c in configurations"
            :key="c.config_id"
            class="list-item"
            :data-onb="c.status === 'PENDING' ? 'tutors-pending' : null"
            :class="{ active: selected?.config_id === c.config_id }"
            @click="selectConfig(c)"
          >
            <div class="item-avatar">
              <span>{{ (c.tutor_full_name || c.tutor_username || '?').charAt(0).toUpperCase() }}</span>
            </div>
            <div class="item-info">
              <span class="item-name">{{ c.tutor_full_name || c.tutor_username || 'Репетитор' }}</span>
              <span v-if="c.status === 'PENDING'" class="item-sub item-sub--pending">
                {{ c.requested_by === 'tutor' ? 'Просит добавить вас — ответьте' : 'Ждёт согласия репетитора' }}
              </span>
              <span class="item-sub" v-else-if="c.hourly_rate">{{ c.hourly_rate }} ₽/час</span>
            </div>
          </div>
          <div v-if="!configurations.length && !loading && !listError" class="empty">
            Нет репетиторов
          </div>
          <div v-if="listError" class="empty" style="color:var(--color-danger)">{{ listError }}</div>
          <div v-if="loading" class="loading">Загрузка...</div>
        </div>

        <div class="detail-panel" v-if="selected" data-onb="tutors-detail">
          <div class="detail-header">
            <h2>{{ selectedDetail?.tutor_full_name || selected.tutor_username || 'Загрузка...' }}</h2>
            <button class="btn btn--dan btn--sm" @click="deleteConfig">Удалить</button>
          </div>

          <div v-if="detailLoading" class="detail-loading">Загрузка данных...</div>
          <div v-if="detailError" class="detail-loading detail-loading--err">{{ detailError }}</div>
          <div v-if="deleteError" class="detail-loading detail-loading--err">{{ deleteError }}</div>

          <template v-else-if="selectedDetail && selectedDetail.status === 'PENDING'">
            <template v-if="selectedDetail.requested_by === 'tutor'">
              <p class="pending-text">Репетитор просит добавить вас в свои ученики. Пока вы не ответите, связь не действует.</p>
              <div class="pending-actions">
                <button type="button" class="btn btn--pri btn--sm" :disabled="answering" @click="answerLink(true)">Принять</button>
                <button type="button" class="btn btn--dan btn--sm" :disabled="answering" @click="answerLink(false)">Отклонить</button>
              </div>
            </template>
            <p v-else class="pending-text">
              Заявка отправлена. Записаться на урок можно будет, когда репетитор подтвердит связь. Отозвать заявку — кнопка «Удалить».
            </p>
            <p v-if="answerErr" class="detail-loading detail-loading--err">{{ answerErr }}</p>
          </template>

          <template v-else-if="selectedDetail">
            <p v-if="selectedDetail.tutor_absence" class="absence-banner" role="note">
              Репетитор {{ selectedDetail.tutor_absence.status === 'SICK' ? 'болеет' : 'в отпуске' }}
              с {{ formatMoment(selectedDetail.tutor_absence.from) }} по {{ formatMoment(selectedDetail.tutor_absence.to) }}.
              В эти даты запись закрыта, уроки заморожены.
            </p>
            <div class="detail-grid">
              <div class="detail-field">
                <span class="detail-label">Имя пользователя</span>
                <span class="detail-value">{{ selectedDetail.tutor_username }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Полное имя</span>
                <span class="detail-value">{{ selectedDetail.tutor_full_name || '—' }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Статус работы</span>
                <span class="detail-value">{{ workStatusLabel(selectedDetail.tutor_work_status) }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Ставка (₽/час)</span>
                <span class="detail-value">{{ selectedDetail.hourly_rate ?? '—' }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Скидка (%)</span>
                <span class="detail-value">{{ selectedDetail.discount ?? '—' }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">ID конфигурации</span>
                <span class="detail-value detail-value--mono">{{ selectedDetail.config_id }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Самозапись</span>
                <span class="detail-value">{{ selectedDetail.allow_self_booking ? 'Разрешена' : 'Запрещена' }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Шаг записи (мин)</span>
                <span class="detail-value">{{ selectedDetail.slot_step_minutes ?? '—' }}</span>
              </div>
              <div class="detail-field">
                <span class="detail-label">Видимость ссылок</span>
                <span class="detail-value">{{ selectedDetail.link_visibility_enabled ? 'Регулируется' : 'Всегда видны' }}</span>
              </div>
              <div class="detail-field" v-if="selectedDetail.link_visibility_enabled">
                <span class="detail-label">Ссылки за (мин)</span>
                <span class="detail-value">{{ selectedDetail.link_lead_time_minutes ?? '—' }}</span>
              </div>
            </div>
            <div v-if="selectedDetail.hourly_rate > 0 && selectedDetail.discount > 0" class="final-price">
              <span class="final-price-label">Итого для вас:</span>
              <span class="final-price-val">{{ finalPrice(selectedDetail.hourly_rate, selectedDetail.discount) }} руб/час</span>
              <span class="final-price-save">−{{ discountAmount(selectedDetail.hourly_rate, selectedDetail.discount) }} руб</span>
            </div>
          </template>
        </div>

        <div class="detail-panel detail-panel--empty" v-else>
          <p>Выберите репетитора</p>
        </div>
      </div>
    </div>

    <div class="modal-overlay" v-if="showAddModal" @click.self="closeModal">
      <div class="modal" role="dialog" aria-modal="true" aria-labelledby="add-tutor-title">
        <h3 id="add-tutor-title" class="modal-title">Добавить репетитора</h3>
        <p class="modal-desc">Введите личный код репетитора — он указан в его профиле</p>
        <div class="form-group">
          <label class="form-label" for="personal_number">Личный код</label>
          <input
            id="personal_number"
            v-model="personalNumber"
            class="form-input"
            :class="{ 'form-input--error': formError }"
            type="text"
            placeholder="Например: IND-AB12CD34"
            autocomplete="off"
            @keyup.enter="addTutor"
            :disabled="addLoading"
          />
          <span class="form-error" v-if="formError">{{ formError }}</span>
        </div>
          <div class="modal-actions">
            <button class="btn btn--gry" @click="closeModal" :disabled="addLoading">Отмена</button>
            <button class="btn btn--pri" @click="addTutor" :disabled="addLoading || !personalNumber.trim()">
            {{ addLoading ? 'Добавление...' : 'Добавить' }}
          </button>
        </div>
      </div>
    </div>
  </MainLayout>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import MainLayout from '../../blocks/layout/MainLayout.vue'
import TutorsTour from './TutorsTour.vue'
import HelpButton from '../../blocks/onboarding/HelpButton.vue'
import GuideOffer from '../../blocks/onboarding/GuideOffer.vue'
import { useUser, useLogout, useEscapeKey, useOnboarding } from '../../composables/index.js'
import {
  loadStudentConfigurations,
  loadStudentConfiguration,
  addTutorByCode,
  removeStudentConfiguration,
  loadMyProfile,
  answerLinkAsStudent,
} from '../../../logic/actions/index.js'
import { logError } from '../../../logic/logger/index.js'
import { finalPrice, discountAmount, formatMoment } from '../../../logic/utils/index.js'
import { WORK_STATUSES } from '../../../logic/constants/index.js'
import { useRosterStore } from '../../../logic/store/index.js'
import { askConfirm } from '../../legacy/testing/kit.js'

const { role, isLoggedIn } = useUser()
const { handleLogout } = useLogout()
const rosterStore = useRosterStore()
const configurations = computed(() => rosterStore.configurations)
const selected = ref(null)
const selectedDetail = ref(null)
const loading = ref(true)
const detailLoading = ref(false)
const listError = ref('')
const detailError = ref('')
const deleteError = ref('')

const showAddModal = ref(false)
useEscapeKey(() => showAddModal.value && !addLoading.value, () => closeModal())
const showTour = ref(false)
const onboarding = useOnboarding()
const personalNumber = ref('')
const formError = ref('')
const addLoading = ref(false)
const myCode = ref('')

function workStatusLabel(value) {
  if (!value) return '—'
  return WORK_STATUSES.find((s) => s.value === value)?.label || value
}

async function fetchConfigurations() {
  loading.value = true
  listError.value = ''
  try {
    await loadStudentConfigurations()
  } catch (e) {
    listError.value = e.status ? 'Не удалось загрузить список репетиторов' : 'Сеть'
    logError('tutors', 'fetchConfigurations:error', { error: e.message })
  }
  loading.value = false
}

// Порядковый номер запроса деталей: последний клик заменяет
// «последний запрос», устаревший ответ не перезаписывает панель
// данными другого репетитора.
let detailSeq = 0

async function selectConfig(config) {
  selected.value = config
  selectedDetail.value = null
  detailLoading.value = true
  detailError.value = ''
  const my = ++detailSeq
  try {
    const detail = await loadStudentConfiguration(config.config_id)
    if (my !== detailSeq) return
    selectedDetail.value = detail
  } catch (e) {
    if (my === detailSeq) {
      detailError.value = e.status ? 'Не удалось загрузить данные репетитора' : 'Сеть'
    }
    logError('tutors', 'selectConfig:error', { error: e.message })
  } finally {
    if (my === detailSeq) detailLoading.value = false
  }
}

// Ответ на заявку репетитора о связи.
const answering = ref(false)
const answerErr = ref('')

async function answerLink(accept) {
  if (!selected.value) return
  answering.value = true
  answerErr.value = ''
  try {
    const id = selected.value.config_id
    await answerLinkAsStudent(id, accept)
    onboarding.touchData()
    const fresh = configurations.value.find((c) => c.config_id === id)
    selected.value = null
    selectedDetail.value = null
    if (fresh) await selectConfig(fresh)
  } catch (e) {
    answerErr.value = e.message || 'Не удалось ответить на заявку'
  } finally {
    answering.value = false
  }
}

async function deleteConfig() {
  if (!selected.value) return
  const ok = await askConfirm('Удалить репетитора?', 'Репетитор пропадёт из вашего списка. Чтобы снова связаться, понадобится новая заявка по личному коду.', { okText: 'Удалить', danger: true })
  if (!ok) return
  deleteError.value = ''
  try {
    await removeStudentConfiguration(selected.value.config_id)
    selected.value = null
    selectedDetail.value = null
  } catch (e) {
    deleteError.value = e.status
      ? e.message || 'Ошибка удаления'
      : 'Сеть'
    logError('tutors', 'deleteConfig:error', { error: e.message })
  }
}

function closeModal() {
  showAddModal.value = false
  personalNumber.value = ''
  formError.value = ''
}

async function addTutor() {
  const code = personalNumber.value.trim()
  if (!code) {
    formError.value = 'Введите личный код'
    return
  }
  formError.value = ''
  addLoading.value = true
  try {
    const data = await addTutorByCode({ personalNumber: code })
    await fetchConfigurations()
    onboarding.touchData()
    const newConfig = configurations.value.find((c) => c.config_id === data.config_id)
    if (newConfig) selectConfig(newConfig)
    closeModal()
  } catch (e) {
    formError.value = e.status
      ? e.message || 'Ошибка добавления'
      : 'Ошибка сети'
  }
  addLoading.value = false
}

onMounted(async () => {
  fetchConfigurations()
  try {
    const me = await loadMyProfile()
    myCode.value = me?.personal_number || ''
  } catch (e) {
    logError('tutors', 'fetchProfile:error', { error: e.message })
  }
})

// Онбординг или ответ репетитора поменял связи — обновить открытую карточку.
watch(onboarding.dataVersion, async () => {
  await fetchConfigurations()
  const current = selected.value && configurations.value.find((c) => c.config_id === selected.value.config_id)
  if (current && current.status !== selected.value.status) await selectConfig(current)
})
</script>

<style scoped>
.item-sub--pending { color: var(--rule-only-border, #d4a72c); }
.pending-text { margin: 12px 0; color: var(--muted, var(--color-gray-600)); font-size: 14px; line-height: 1.5; }
.pending-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.absence-banner {
  margin: 12px 0; padding: 10px 12px; border-radius: var(--r-sm, 8px); font-size: 14px; line-height: 1.5;
  border: 1px solid var(--rule-except-border, #c77d3a); background: var(--rule-except-bg, transparent);
}
.tutors-page { display: flex; flex-direction: column; }
.header-actions { display: flex; align-items: center; gap: 8px; }
.my-code { font-size: 13px; color: var(--color-gray-700); margin: 8px 0 0; }
.my-code .mono { font-family: monospace; font-size: 13px; }

.content-grid { display: grid; grid-template-columns: 300px 1fr; gap: 16px; min-height: 400px; }

.list-panel { background: var(--surface); border-radius: 12px; border: 1px solid var(--color-gray-200); overflow: hidden; }
.list-item {
  display: flex; align-items: center; gap: 12px; padding: 12px 16px;
  cursor: pointer; border-bottom: 1px solid var(--color-gray-100); transition: background 150ms;
}
.list-item:hover { background: var(--color-gray-50); }
.list-item.active { background: color-mix(in srgb, var(--accent) 10%, transparent); border-left: 3px solid var(--color-accent); }
.item-avatar {
  width: 40px; height: 40px; border-radius: 50%; background: var(--accent);
  display: flex; align-items: center; justify-content: center; color: var(--on-accent); font-weight: 600;
}
.item-info { display: flex; flex-direction: column; gap: 2px; }
.item-name { font-weight: 500; color: var(--color-gray-800); }
.item-sub { font-size: 12px; color: var(--color-gray-600); }

.detail-panel { background: var(--surface); border-radius: 12px; border: 1px solid var(--color-gray-200); padding: 24px; }
.detail-panel--empty { display: flex; align-items: center; justify-content: center; color: var(--color-gray-500); }
/* .detail-header/.detail-label/.detail-value — из base.css (single source). */
.detail-loading { padding: 24px; text-align: center; color: var(--color-gray-500); }
.detail-loading--err { color: var(--color-danger); }

.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.detail-field { display: flex; flex-direction: column; gap: 4px; }
/* .detail-label/.detail-value — из base.css (single source). */
.detail-value--mono { font-family: monospace; font-size: 13px; }

.final-price {
  display: flex; align-items: center; gap: 8px; padding: 10px 12px;
  background: var(--color-accent-50); border: 1px solid var(--color-accent-100); border-radius: 8px;
  margin-top: 16px;
}
.final-price-label { font-size: 13px; color: var(--color-gray-700); }
.final-price-val { font-size: 15px; font-weight: 600; color: var(--color-accent-dark); }
.final-price-save { font-size: 12px; color: var(--color-success); font-weight: 500; }

.modal-desc { margin: 0 0 20px; font-size: 14px; color: var(--color-gray-600); }
.form-input--error { border-color: var(--color-danger); }
.form-error { font-size: 12px; color: var(--color-danger); min-height: 16px; }

.content-grid { grid-template-columns: minmax(240px, 300px) minmax(0, 1fr); }
.list-panel, .detail-panel { min-width: 0; }
.item-info { min-width: 0; overflow-wrap: anywhere; }
@media (max-width: 850px) { .content-grid { grid-template-columns: minmax(0, 1fr); } .list-panel { max-height: 280px; overflow-y: auto; } .detail-panel--empty { min-height: 180px; } }
@media (max-width: 600px) { .detail-grid { grid-template-columns: minmax(0, 1fr); } .detail-panel { padding: 16px; } }
</style>
