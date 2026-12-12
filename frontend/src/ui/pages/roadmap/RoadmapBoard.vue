<template>
  <section ref="rootRef" class="pp rm" data-onb="roadmap-board" :class="{ 'rm--compact': compact }" :aria-label="ariaLabel">
    <div v-if="error && !map" class="notice error" role="alert">{{ error }}</div>
    <div v-else-if="!map" class="skeleton tall" aria-hidden="true"></div>
    <template v-else>
      <div class="rm-bar">
        <p class="rm-note">{{ note }}</p>
        <div class="rm-bar-actions">
          <router-link v-if="fullLink" :to="fullLink" class="ibtn bordered" data-tip="На всю страницу" aria-label="Открыть карту на всю страницу">
            <UiIcon name="open" />
          </router-link>
          <button v-if="editable" type="button" class="btn ghost small" data-onb="roadmap-homework" @click="openNew('planned', true)">
            <UiIcon name="pin" /> Задание
          </button>
          <button v-if="editable" type="button" class="btn primary small" @click="openNew('inbox')">
            <UiIcon name="plus" /> Карточка
          </button>
        </div>
      </div>
      <p v-if="moveError" class="error-text" role="alert">{{ moveError }}</p>

      <!-- Узкая ширина: подписи дорожек над «рельсами» -->
      <ul v-if="compact" class="rm-legend" aria-label="Дорожки">
        <li v-for="lane in ROADMAP_LANES" :key="lane.value" :style="{ '--lane': lane.color }" :title="lane.hint">
          <span class="rm-dot"></span>{{ lane.label }}<small>{{ counts[lane.value] }}</small>
        </li>
      </ul>

      <div v-if="!cards.length" class="empty">
        <p class="muted">{{ editable ? 'Карта пока пуста. Карточки уроков появятся сами, свою можно добавить кнопкой «Карточка».' : 'Карта пока пуста.' }}</p>
      </div>

      <div v-else class="rm-scroll">
        <div ref="boardRef" class="rm-board" :style="boardStyle">
          <!-- Дорожки: колонки (широко) или рельсы (узко) -->
          <div
            v-for="(lane, li) in ROADMAP_LANES"
            :key="`lane-${lane.value}`"
            class="rm-lane"
            :style="{ gridColumn: li + 1, gridRow: `1 / ${rowCount + 1}`, '--lane': lane.color }"
          ></div>

          <template v-if="!compact">
            <header
              v-for="(lane, li) in ROADMAP_LANES"
              :key="`head-${lane.value}`"
              class="rm-head"
              :style="{ gridColumn: li + 1, gridRow: 1, '--lane': lane.color }"
            >
              <span class="rm-dot"></span>
              <span class="rm-head-text">
                <strong>{{ lane.label }}</strong>
                <small>{{ lane.hint }}</small>
              </span>
              <span class="rm-count">{{ counts[lane.value] }}</span>
              <button
                v-if="editable"
                type="button"
                class="ibtn rm-add"
                data-tip="Добавить карточку"
                :aria-label="`Новая карточка на дорожке «${lane.label}»`"
                @click="openNew(lane.value)"
              ><UiIcon name="plus" /></button>
            </header>
          </template>

          <svg class="rm-links" :width="svgSize.w" :height="svgSize.h" :viewBox="`0 0 ${svgSize.w} ${svgSize.h}`" aria-hidden="true">
            <g v-for="link in links" :key="link.key" :style="{ '--lane': link.color }">
              <path class="rm-link" :d="link.d" />
              <circle v-if="!compact" class="rm-port" :cx="link.from.x" :cy="link.from.y" r="3.5" />
              <path v-if="!compact" class="rm-arrow" :d="`M${link.to.x - 4.5} ${link.to.y - 6}L${link.to.x} ${link.to.y - 1}L${link.to.x + 4.5} ${link.to.y - 6}`" />
            </g>
          </svg>

          <template v-if="dragId !== null && !compact">
            <template v-for="(_, row) in cards" :key="`drop-${row}`">
              <div
                v-for="(lane, li) in ROADMAP_LANES"
                :key="`drop-${row}-${lane.value}`"
                class="rm-drop"
                :class="{ 'rm-drop--over': over === `${row}:${lane.value}` }"
                :style="{ gridColumn: li + 1, gridRow: row + firstRow, '--lane': lane.color }"
                @dragover.prevent="over = `${row}:${lane.value}`"
                @dragleave="over = over === `${row}:${lane.value}` ? '' : over"
                @drop.prevent="dropAt(row, lane.value)"
              ></div>
            </template>
          </template>

          <template v-for="(card, i) in cards" :key="card.id">
            <span
              v-if="compact"
              class="rm-node"
              :data-anchor="card.id"
              :style="{ gridColumn: laneIndex(card.lane) + 1, gridRow: i + firstRow, '--lane': laneColor(card.lane) }"
            ></span>
            <RoadmapCard
              :data-anchor="compact ? null : card.id"
              :card="card"
              :editable="editable"
              :draggable-card="editable && !compact"
              :first="i === 0"
              :last="i === cards.length - 1"
              :dragging="dragId === card.id"
              :style="{ gridColumn: compact ? 5 : laneIndex(card.lane) + 1, gridRow: i + firstRow }"
              @open="openCard(card)"
              @lane="(step) => move(card, { lane: neighbourLane(card.lane, step) })"
              @step="(step) => move(card, { index: i + step })"
              @dragstart="dragId = card.id"
              @dragend="dragId = null; over = ''"
            />
          </template>
        </div>
      </div>
    </template>

    <CardEditor
      ref="editorRef"
      :student-user-id="mode === 'tutor' ? partnerId : null"
      :editable="editable"
      :role="mode"
      :can-mark="canMark"
    />
  </section>
</template>

<script setup>
// Дорожная карта ученика: четыре дорожки, карточки — узлы одной линейной цепочки.
// Узел i стоит в строке i на своей дорожке; соседние узлы соединены линией «вниз — вбок — вниз».
// Широко: дорожки — колонки, линии идут от карточки к карточке. Узко (меньше 880px по ширине
// самой карты, например во вкладке карточки ученика или на телефоне): дорожки — четыре «рельса»
// слева, узлы — точки на рельсах, карточки — справа во всю ширину.
// mode="tutor" — карта ученика partnerId (правка, пока связь действует); mode="student" — карта у репетитора partnerId.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { UiIcon } from '../../components/index.js'
import RoadmapCard from './RoadmapCard.vue'
import CardEditor from './CardEditor.vue'
import { ROADMAP_LANES } from '../../../logic/constants/index.js'
import { loadStudentRoadmap, loadTutorRoadmap, moveRoadmapCard } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import { connectorPath, laneIndex, neighbourLane } from '../../../logic/utils/index.js'

const props = defineProps({
  mode: { type: String, default: 'student', validator: (v) => ['tutor', 'student'].includes(v) },
  partnerId: { type: Number, required: true },
  fullLink: { type: String, default: '' },
})

const COMPACT_WIDTH = 880
const store = useRoadmapStore()
const route = useRoute()
const router = useRouter()
const error = ref('')
const moveError = ref('')
const rootRef = ref(null)
const boardRef = ref(null)
const editorRef = ref(null)
const dragId = ref(null)
const over = ref('')
const links = ref([])
const svgSize = ref({ w: 0, h: 0 })
const compact = ref(false)

const mapKey = computed(() => `${props.mode}:${props.partnerId}`)
const map = computed(() => (store.key === mapKey.value ? store.map : null))
const cards = computed(() => map.value?.cards || [])
const editable = computed(() => props.mode === 'tutor' && !!map.value?.can_edit)
const counts = computed(() => Object.fromEntries(ROADMAP_LANES.map((l) => [l.value, cards.value.filter((c) => c.lane === l.value).length])))
const ariaLabel = computed(() => (props.mode === 'tutor' ? 'Дорожная карта ученика' : 'Моя дорожная карта'))
const firstRow = computed(() => (compact.value ? 1 : 2))
const rowCount = computed(() => cards.value.length + firstRow.value - 1)
const boardStyle = computed(() => ({ gridTemplateRows: `${compact.value ? '' : 'auto '}repeat(${Math.max(cards.value.length, 1)}, auto)` }))
const note = computed(() => {
  if (props.mode === 'student') return `Карту ведёт ${map.value?.tutor?.name || 'репетитор'}. Нажмите на карточку, чтобы прочитать её целиком.`
  if (!editable.value) return 'Связи с учеником сейчас нет — карта доступна только для чтения.'
  return compact.value
    ? 'Карточки уроков появляются сами. Переносите карточки значками на карточке.'
    : 'Карточки уроков появляются сами. Переносите карточки значками или перетаскиванием.'
})
// Ученик отмечает ДЗ, пока связь с репетитором действует.
const canMark = computed(() => props.mode === 'student'
  && !!store.partners.find((p) => p.tutor.user_id === props.partnerId)?.linked)
const laneColor = (lane) => (ROADMAP_LANES.find((l) => l.value === lane) || ROADMAP_LANES[0]).color

async function load() {
  error.value = ''
  try {
    if (props.mode === 'tutor') await loadTutorRoadmap(props.partnerId)
    else await loadStudentRoadmap(props.partnerId)
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить карту'
  }
}

function openNew(lane, homework = false) {
  editorRef.value?.open(null, lane, { homework })
}

// ?card=<id> (переход из списка заданий) — открыть эту карточку, когда карта загрузится.
watch([map, () => route.query.card], ([current, wanted]) => {
  const id = Number(wanted)
  if (!current || !id) return
  const card = current.cards.find((c) => c.id === id)
  const { card: _drop, ...query } = route.query
  router.replace({ query })
  if (card) nextTick(() => editorRef.value?.open(card))
}, { immediate: true })
function openCard(card) {
  if (dragId.value !== null) return
  editorRef.value?.open(card)
}

async function move(card, target) {
  if (!editable.value) return
  moveError.value = ''
  try {
    await moveRoadmapCard(props.partnerId, card.id, target)
  } catch (e) {
    moveError.value = e.message || 'Не удалось перенести карточку'
  }
}

function dropAt(row, lane) {
  const id = dragId.value
  dragId.value = null
  over.value = ''
  const card = cards.value.find((c) => c.id === id)
  if (card) move(card, { lane, index: row })
}

// Линии цепочки. Широко: от низа карточки к верху следующей, горизонтальный участок —
// посередине промежутка между строками. Узко: между центрами точек на рельсах.
function drawLinks() {
  const board = boardRef.value
  if (!board) {
    links.value = []
    return
  }
  const box = board.getBoundingClientRect()
  svgSize.value = { w: Math.ceil(box.width), h: Math.ceil(box.height) }
  const rects = cards.value.map((c) => board.querySelector(`[data-anchor="${c.id}"]`)?.getBoundingClientRect())
  const next = []
  for (let i = 0; i + 1 < rects.length; i++) {
    const a = rects[i]
    const b = rects[i + 1]
    if (!a || !b) continue
    let from
    let to
    let mid
    if (compact.value) {
      from = { x: a.left + a.width / 2 - box.left, y: a.top + a.height / 2 - box.top }
      to = { x: b.left + b.width / 2 - box.left, y: b.top + b.height / 2 - box.top }
      mid = (from.y + to.y) / 2
    } else {
      from = { x: a.left + a.width / 2 - box.left, y: a.bottom - box.top }
      to = { x: b.left + b.width / 2 - box.left, y: b.top - box.top }
      mid = from.y + (to.y - from.y) / 2
    }
    next.push({
      key: `${cards.value[i].id}-${cards.value[i + 1].id}`,
      d: connectorPath(from, to, mid, compact.value ? 6 : 12),
      from,
      to,
      color: laneColor(cards.value[i + 1].lane),
    })
  }
  links.value = next
}

let observer = null
let frame = 0
function redraw() {
  cancelAnimationFrame(frame)
  nextTick(() => { frame = requestAnimationFrame(drawLinks) })
}
function measure() {
  const width = rootRef.value?.clientWidth || 0
  if (width) compact.value = width < COMPACT_WIDTH
  redraw()
}

watch(mapKey, load)
watch([cards, compact], redraw, { deep: true })
watch(boardRef, (el, old) => {
  if (old && observer) observer.unobserve(old)
  if (el && observer) observer.observe(el)
  redraw()
})

onMounted(() => {
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(measure)
    if (rootRef.value) observer.observe(rootRef.value)
    if (boardRef.value) observer.observe(boardRef.value)
  }
  measure()
  load()
})
onBeforeUnmount(() => {
  observer?.disconnect()
  cancelAnimationFrame(frame)
})

defineExpose({ reload: load })
</script>

<style scoped>
.rm { display: grid; gap: 16px; min-width: 0; }
.rm .skeleton { height: 320px; }
.rm-bar { display: flex; align-items: center; justify-content: space-between; gap: 8px 16px; flex-wrap: wrap; }
.rm-note { margin: 0; font-size: 13px; color: var(--muted); }
.rm-bar-actions { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.rm-bar-actions .btn :deep(.ui-icon) { width: 16px; height: 16px; }
.rm-bar-actions .ibtn :deep(.ui-icon) { width: 17px; height: 17px; }
.rm-bar-actions [data-tip]::after { left: auto; right: 0; transform: translateY(-3px); }
.rm-bar-actions [data-tip]:hover::after, .rm-bar-actions [data-tip]:focus-visible::after { transform: none; }

.rm-scroll { min-width: 0; }
.rm-board {
  position: relative; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
  column-gap: 16px; row-gap: 24px; padding-bottom: 16px;
}

/* Дорожки-колонки */
.rm-lane {
  border: 1px solid var(--line); border-radius: var(--r-lg); margin-bottom: -16px;
  background: color-mix(in srgb, var(--surface) 55%, transparent);
  box-shadow: inset 0 2px 0 var(--lane);
}
.rm-head {
  position: relative; z-index: 2; display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center; gap: 8px; padding: 16px 8px 0 16px;
}
.rm-head-text { display: grid; min-width: 0; line-height: 1.3; }
.rm-head-text strong, .rm-head-text small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rm-head-text strong { font-size: 14px; font-weight: 600; color: var(--text); }
.rm-head-text small { font-size: 12px; color: var(--muted); }
.rm-count {
  min-width: 22px; padding: 2px 7px; border-radius: 999px; background: var(--surface-2);
  font-size: 12px; line-height: 1.4; text-align: center; color: var(--muted); font-variant-numeric: tabular-nums;
}
.rm-add { width: 28px; height: 28px; }
.rm-add :deep(.ui-icon) { width: 16px; height: 16px; }
.rm-head .rm-add[data-tip]::after { left: auto; right: 0; transform: translateY(-3px); }
.rm-head .rm-add[data-tip]:hover::after, .rm-head .rm-add[data-tip]:focus-visible::after { transform: none; }
.rm-dot { width: 10px; height: 10px; border-radius: 50%; flex: none; background: var(--lane); box-shadow: 0 0 0 3px color-mix(in srgb, var(--lane) 22%, transparent); }
.rm-board > :deep(.rm-card) { margin: 0 8px; }

/* Линии цепочки */
.rm-links { position: absolute; inset: 0; z-index: 3; pointer-events: none; overflow: visible; }
.rm-link { fill: none; stroke: color-mix(in srgb, var(--lane) 70%, var(--line-strong)); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.rm-port { fill: var(--surface); stroke: color-mix(in srgb, var(--lane) 70%, var(--line-strong)); stroke-width: 2; }
.rm-arrow { fill: none; stroke: color-mix(in srgb, var(--lane) 70%, var(--line-strong)); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }

/* Перетаскивание */
.rm-drop {
  z-index: 3; margin: 0 8px; min-height: 56px; border: 1px dashed color-mix(in srgb, var(--lane) 55%, transparent);
  border-radius: var(--r-lg); background: color-mix(in srgb, var(--lane) 6%, transparent);
}
.rm-drop--over { border-style: solid; background: color-mix(in srgb, var(--lane) 16%, transparent); }

/* Узкая ширина: рельсы и точки */
.rm-legend { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; list-style: none; }
.rm-legend li {
  display: inline-flex; align-items: center; gap: 8px; padding: 4px 10px; border: 1px solid var(--line);
  border-radius: 999px; font-size: 13px; color: var(--text);
}
.rm-legend .rm-dot { width: 8px; height: 8px; }
.rm-legend small { color: var(--muted); font-variant-numeric: tabular-nums; }
.rm--compact .rm-board { grid-template-columns: repeat(4, 14px) minmax(0, 1fr); column-gap: 6px; row-gap: 16px; padding-bottom: 0; }
.rm--compact .rm-lane {
  justify-self: center; width: 2px; margin: -8px 0; border: 0; border-radius: 2px; box-shadow: none;
  background: color-mix(in srgb, var(--lane) 22%, transparent);
}
.rm--compact .rm-board > :deep(.rm-card) { margin: 0 0 0 8px; }
.rm-node {
  position: relative; z-index: 4; align-self: center; justify-self: center; width: 12px; height: 12px; border-radius: 50%;
  background: var(--surface); border: 3px solid var(--lane);
}
</style>
