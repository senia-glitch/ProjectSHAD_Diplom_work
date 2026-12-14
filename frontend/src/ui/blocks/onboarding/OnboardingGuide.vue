<template>
  <Teleport :to="layer">
    <template v-if="guide && step && item">
      <div v-if="ring" class="onb-ring" :style="ring" aria-hidden="true"></div>
      <button
        v-if="collapsed"
        type="button"
        class="onb-pill"
        :aria-label="`Развернуть подсказку: ${item?.title || ''}`"
        @click="collapsed = false"
      >Подсказка · шаг {{ idx + 1 }} из {{ guide.steps.length }}</button>
      <section
        v-else
        class="onb-card"
        :class="[`onb-card--${place}`, { 'onb-card--dock': docked }]"
        :style="cardStyle"
        role="dialog"
        aria-live="polite"
        :aria-label="`Подсказка: ${item?.title || ''}`"
        data-onb-card
      >
        <div class="onb-top">
          <span class="onb-step">{{ item?.title || 'Подсказка' }} · шаг {{ idx + 1 }} из {{ guide.steps.length }}</span>
          <span class="onb-top-btns">
            <button type="button" class="onb-x" aria-label="Свернуть подсказку" title="Свернуть" @click="collapsed = true">–</button>
            <button type="button" class="onb-x" aria-label="Закрыть подсказку" title="Закрыть" @click="close">×</button>
          </span>
        </div>
        <div class="onb-title">{{ step.title }}</div>
        <div class="onb-text">{{ step.text }}</div>
        <p v-if="offRoute" class="onb-note">Этот шаг — в разделе «{{ blockTitle }}».</p>
        <div class="onb-actions">
          <button v-if="item?.post" type="button" class="onb-link" @click="showPost = true">Пояснение и видео</button>
          <span class="onb-spacer"></span>
          <button v-if="offRoute" type="button" class="btn btn--pri btn--sm primary small" @click="router.push(stepHome(step))">Перейти</button>
          <template v-else>
            <button v-if="idx > 0 && run?.replay" type="button" class="btn btn--gry btn--sm ghost small" @click="goTo(idx - 1)">Назад</button>
            <button v-if="step.until?.check" type="button" class="btn btn--gry btn--sm ghost small" :disabled="checking" @click="pollCheck">
              {{ checking ? 'Проверяю…' : 'Проверить' }}
            </button>
            <button v-if="canNext" type="button" class="btn btn--pri btn--sm primary small" @click="advance">{{ isLast ? 'Готово' : 'Дальше' }}</button>
          </template>
        </div>
      </section>

      <div v-if="showPost" class="onb-post-overlay" @click.self="showPost = false">
        <div class="onb-post" role="dialog" aria-modal="true" :aria-label="item?.title">
          <div class="onb-post-head">
            <h3>{{ item?.title }}</h3>
            <button type="button" class="onb-x" aria-label="Закрыть" @click="showPost = false">×</button>
          </div>
          <MarkdownView :source="item?.post || ''" />
        </div>
      </div>
    </template>
  </Teleport>
</template>

<script setup>
// Сквозной сценарий онбординга: подсвечивает элемент текущего шага и ведёт по экранам.
// Интерфейс не блокируется — пользователь сам нажимает подсвеченное; шаг засчитывается
// по действию (элемент появился, страница сообщила сигнал) или по данным (проверка).
// При первом прохождении уже сделанные по данным шаги пропускаются; при повторном
// («Пройти снова») ничего не пропускается и есть кнопка «Дальше».
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MarkdownView from '../../components/MarkdownView.vue'
import { useEscapeKey, useOnboarding, useUser } from '../../composables/index.js'
import { BLOCKS, findTarget, guideFor, onStepRoute, stepHome, stepIndex } from '../../composables/onboardingCatalog.js'
import { toast } from '../../legacy/testing/kit.js'

const CHECK_EVERY_MS = 8000
const TICK_MS = 350
const MISSING_TICKS = 4
const GAP = 14
const CARD_W = 320
const EDGE = 12
const SCROLL_TRIES = 3
const SCROLL_RETRY_MS = 1200

const route = useRoute()
const router = useRouter()
const onb = useOnboarding()
const { userId, role } = useUser()

const showPost = ref(false)
useEscapeKey(() => showPost.value, () => { showPost.value = false })
const checking = ref(false)
const ring = ref(null)
const cardStyle = ref({})
const place = ref('bottom')
const docked = ref(true)
// Свёрнутая подсказка не закрывает поля, с которыми работают; новый шаг её раскрывает.
const collapsed = ref(false)

const run = onb.run
const guide = computed(() => (run.value ? guideFor(run.value.key) : null))
const idx = computed(() => run.value?.step ?? 0)
const step = computed(() => guide.value?.steps[idx.value] || null)
const item = computed(() => (run.value ? onb.byKey(run.value.key) : null))
const isLast = computed(() => guide.value && idx.value === guide.value.steps.length - 1)
const canNext = computed(() => !!run.value?.replay || !!step.value?.manual)
const offRoute = computed(() => !!step.value && !onStepRoute(step.value, route.path))
const blockTitle = computed(() => BLOCKS[guide.value?.block]?.title || '')
// Открытое модальное окно (<dialog>) лежит в верхнем слое браузера и делает остальное
// недоступным: подсказку к элементу внутри окна кладём в само окно.
const layer = ref('body')

let token = 0
let signalBase = 0
let missing = 0
let lastCheck = 0
// Прокрутка к цели шага: повторяется, пока цель ни разу не была на экране
// (плавную прокрутку может прервать закрытие окна справки), но не дольше SCROLL_TRIES раз.
let seen = false
let scrollTries = 0
let scrolledAt = 0

function goTo(i) {
  onb.goTo(i)
}

async function finish() {
  const key = run.value.key
  const title = item.value?.title || 'Сценарий'
  onb.stop()
  toast(`Готово: «${title}»`)
  try {
    await onb.setState(key, 'done')
  } catch { /* прогресс не записался — сценарий останется непройденным */ }
}

function advance() {
  if (!guide.value) return
  if (isLast.value) finish()
  else goTo(idx.value + 1)
}

function close() {
  showPost.value = false
  onb.stop()
}

async function pollCheck() {
  const name = step.value?.until?.check
  if (!name || checking.value) return
  const my = token
  checking.value = true
  lastCheck = Date.now()
  const ok = await onb.check(name)
  checking.value = false
  if (ok && my === token) {
    onb.touchData()
    advance()
  }
}

async function enterStep() {
  const my = ++token
  missing = 0
  seen = false
  scrollTries = 0
  scrolledAt = 0
  lastCheck = Date.now()
  const st = step.value
  if (!st) return
  signalBase = st.until?.signal ? onb.signals.value[st.until.signal] || 0 : 0
  if (!run.value.replay && st.skipIf && (await onb.check(st.skipIf)) && my === token) {
    onb.touchData()
    advance()
  }
}

function layout(target) {
  const vw = window.innerWidth
  const vh = window.innerHeight
  if (!target || vw < 640) {
    docked.value = true
    place.value = 'dock'
    cardStyle.value = dockStyle(target, vw, vh)
    if (!target) return
  }
  // Высокий элемент (сетка недели) виден частично: рамка и подсказка — по видимой части,
  // рамка не заходит на шапку сайта.
  const box = target.getBoundingClientRect()
  const header = target.closest('dialog[open]') ? 0 : Math.max(0, document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0)
  const visTop = Math.max(box.top, header + 8)
  const visBottom = Math.max(Math.min(box.bottom, vh - 8), visTop)
  const r = { left: box.left, right: box.right, width: box.width, top: visTop, bottom: visBottom, height: visBottom - visTop }
  ring.value = { left: `${r.left - 6}px`, top: `${r.top - 6}px`, width: `${r.width + 12}px`, height: `${r.height + 12}px` }
  if (vw < 640) return
  docked.value = false
  const h = 200
  const space = { bottom: vh - r.bottom, top: r.top - header, right: vw - r.right, left: r.left }
  const need = { bottom: h + GAP, top: h + GAP, right: CARD_W + GAP, left: CARD_W + GAP }
  const order = [step.value.prefer || 'bottom', 'bottom', 'top', 'left', 'right']
  const p = order.find((k) => space[k] >= need[k]) || 'dock'
  place.value = p
  const clamp = (v, min, max) => Math.max(min, Math.min(max, v))
  let left
  let top
  if (p === 'bottom' || p === 'top') {
    left = clamp(r.left + r.width / 2 - CARD_W / 2, EDGE, vw - CARD_W - EDGE)
    top = p === 'bottom' ? r.bottom + GAP : Math.max(header + EDGE, r.top - GAP - h)
  } else if (p === 'left' || p === 'right') {
    left = p === 'left' ? r.left - GAP - CARD_W : r.right + GAP
    top = clamp(r.top + r.height / 2 - h / 2, header + EDGE, vh - h - EDGE)
  } else {
    docked.value = true
    cardStyle.value = dockStyle(target, vw, vh)
    return
  }
  top = clamp(top, header + EDGE, Math.max(header + EDGE, vh - h - EDGE))
  cardStyle.value = { left: `${left}px`, top: `${top}px`, width: `${CARD_W}px` }
}

// Места для подсказки рядом с целью нет: из углов экрана выбираем тот, где карточка
// не закрывает кнопки и поля цели (у окон и форм они обычно внизу справа).
function dockStyle(target, vw, vh) {
  const narrow = vw < 640
  const h = document.querySelector('[data-onb-card]')?.offsetHeight || 170
  const w = narrow ? vw - EDGE * 2 : CARD_W
  const inModal = !!target?.closest('dialog[open]')
  const headerBottom = inModal ? 0 : Math.max(0, document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0)
  const topY = headerBottom + EDGE
  const corners = narrow
    ? [{ x: EDGE, y: vh - EDGE - h, s: { left: `${EDGE}px`, right: `${EDGE}px`, bottom: `${EDGE}px` } },
       { x: EDGE, y: topY, s: { left: `${EDGE}px`, right: `${EDGE}px`, top: `${topY}px` } }]
    : [{ x: vw - 20 - w, y: vh - 20 - h, s: { right: '20px', bottom: '20px', width: `${w}px` } },
       { x: 20, y: vh - 20 - h, s: { left: '20px', bottom: '20px', width: `${w}px` } },
       { x: vw - 20 - w, y: topY, s: { right: '20px', top: `${topY}px`, width: `${w}px` } },
       { x: 20, y: topY, s: { left: '20px', top: `${topY}px`, width: `${w}px` } }]
  if (!target) return corners[0].s
  const controls = [...target.querySelectorAll('button, a[href], input, select, textarea, [role="tab"]')]
    .map((el) => el.getBoundingClientRect())
    .filter((r) => r.width && r.height)
  const covered = (c) => controls.filter((r) => r.right > c.x && r.left < c.x + w && r.bottom > c.y && r.top < c.y + h).length
  let best = corners[0]
  let bestScore = covered(best)
  for (const c of corners.slice(1)) {
    const score = covered(c)
    if (score < bestScore) { best = c; bestScore = score }
  }
  return best.s
}

// Верхнее открытое модальное окно: showModal() делает всё вне него недоступным.
function topModal() {
  const open = [...document.querySelectorAll('dialog[open]')]
  for (let i = open.length - 1; i >= 0; i -= 1) {
    try {
      if (open[i].matches(':modal')) return open[i]
    } catch {
      return open[i]
    }
  }
  return null
}

function visible(sel) {
  return [...document.querySelectorAll(sel)].some((el) => {
    const r = el.getBoundingClientRect()
    return r.width > 0 || r.height > 0
  })
}

function tick() {
  const st = step.value
  if (!st || !run.value || !item.value) return
  if (offRoute.value) {
    ring.value = null
    layer.value = topModal() || 'body'
    layout(null)
    return
  }
  const target = findTarget(st)
  if (target && !seen) {
    const r = target.getBoundingClientRect()
    const vh = window.innerHeight
    const out = r.height > vh - 110 ? (r.bottom < 120 || r.top > vh - 120) : (r.top < 70 || r.bottom > vh - 40)
    if (!out) seen = true
    else if (scrollTries < SCROLL_TRIES && Date.now() - scrolledAt > SCROLL_RETRY_MS) {
      scrollTries += 1
      scrolledAt = Date.now()
      target.scrollIntoView({ block: 'center', behavior: 'smooth' })
    }
  }
  if (!target) ring.value = null
  const own = target?.closest('dialog[open]') || null
  // Цель закрыта чужим модальным окном (или её нет, а окно открыто): подсказку кладём
  // в это окно, иначе её кнопки не нажать; рамку не рисуем — цель всё равно недоступна.
  const blocker = own ? null : topModal()
  const modal = own || blocker
  if ((modal || 'body') !== layer.value) layer.value = modal || 'body'
  if (blocker) {
    ring.value = null
    docked.value = true
    place.value = 'dock'
    cardStyle.value = dockStyle(blocker, window.innerWidth, window.innerHeight)
  } else {
    layout(target)
  }
  const until = st.until || {}
  if (until.sel && visible(until.sel)) return advance()
  if (until.signal && (onb.signals.value[until.signal] || 0) > signalBase) return advance()
  // При повторном прохождении данные уже есть: шаг не перескакивает сам, читается в своём темпе.
  if (until.check && !run.value.replay && !checking.value && Date.now() - lastCheck > CHECK_EVERY_MS) pollCheck()
  if (!run.value.replay && st.ifMissing) {
    missing = target ? 0 : missing + 1
    if (missing >= MISSING_TICKS) goTo(stepIndex(guide.value, st.ifMissing))
  }
}

// Список сценариев роли — один раз на пользователя; выход прекращает проход.
watch([userId, role], ([id, r], old) => {
  if (old && old[0] && old[0] !== id) onb.stop()
  onb.load(id, r)
}, { immediate: true })

// Страница сообщила об изменении данных (ответ на заявку) — проверить шаг сразу, не ждать опроса.
watch(onb.dataVersion, () => {
  if (step.value?.until?.check && !run.value?.replay) pollCheck()
})
watch(() => [run.value?.key, run.value?.step, run.value?.replay], () => {
  ring.value = null
  collapsed.value = false
  if (run.value) enterStep()
}, { immediate: true })

let timer = 0
onMounted(() => {
  timer = setInterval(tick, TICK_MS)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.onb-ring {
  position: fixed; z-index: 1190; pointer-events: none;
  border: 2px solid var(--accent); border-radius: 10px;
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 25%, transparent);
  animation: onb-pulse 1.8s ease-in-out infinite;
  transition: left .15s, top .15s, width .15s, height .15s;
}
@keyframes onb-pulse {
  50% { box-shadow: 0 0 0 8px color-mix(in srgb, var(--accent) 12%, transparent); }
}
.onb-card {
  position: fixed; z-index: 1200;
  background: var(--surface); color: var(--text);
  border: 1px solid var(--line-strong); border-radius: 14px; padding: 12px 14px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
}
.onb-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }
.onb-step { font-size: 11px; font-weight: 600; color: var(--muted); letter-spacing: .3px; }
.onb-x {
  background: none; border: none; cursor: pointer; color: var(--muted);
  font-size: 18px; line-height: 1; padding: 0 2px;
}
.onb-x:hover { color: var(--text); }
.onb-top-btns { display: inline-flex; align-items: center; gap: 6px; }
.onb-pill {
  position: fixed; z-index: 1200; right: 20px; bottom: 20px;
  background: var(--surface); color: var(--text); cursor: pointer;
  border: 1px solid color-mix(in srgb, var(--accent) 55%, var(--line-strong)); border-radius: 999px;
  padding: 8px 14px; font-size: 12px; font-weight: 600;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
}
.onb-pill:hover { border-color: var(--accent); }
.onb-title { font-size: 15px; font-weight: 700; margin-bottom: 4px; }
.onb-text { font-size: 13px; line-height: 1.5; }
.onb-note { font-size: 12px; color: var(--muted); margin: 6px 0 0; }
.onb-actions { display: flex; align-items: center; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
.onb-spacer { flex: 1; }
.onb-link {
  background: none; border: none; padding: 0; cursor: pointer;
  color: var(--accent); font-size: 12px; text-decoration: underline;
}
.onb-post-overlay {
  position: fixed; inset: 0; z-index: 1300; background: var(--overlay);
  display: flex; align-items: center; justify-content: center; padding: 16px;
}
.onb-post {
  background: var(--surface); color: var(--text); border: 1px solid var(--line-strong);
  border-radius: 14px; padding: 16px 18px; width: min(640px, 100%); max-height: 85vh; overflow-y: auto;
}
.onb-post-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.onb-post-head h3 { margin: 0; font-size: 16px; }
</style>
