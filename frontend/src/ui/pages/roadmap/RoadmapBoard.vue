<template>
  <section class="rm" :aria-label="ariaLabel">
    <div v-if="loading && !map" class="rm-state">Загрузка карты…</div>
    <div v-else-if="error && !map" class="rm-state rm-state--err">{{ error }}</div>
    <template v-else-if="map">
      <div class="rm-bar">
        <p v-if="!map.can_edit && mode === 'tutor'" class="rm-note">Связи с учеником сейчас нет — карта доступна только для чтения.</p>
        <p v-else-if="mode === 'student'" class="rm-note">Карту ведёт репетитор {{ map.tutor.name }}. Нажмите на карточку, чтобы прочитать её целиком.</p>
        <p v-else class="rm-note">Карточки уроков появляются сами. Переносите карточки кнопками или перетаскиванием.</p>
        <button v-if="editable" type="button" class="btn btn--pri btn--sm" @click="openNew('inbox')">
          <UiIcon name="plus" /> Карточка
        </button>
      </div>
      <p v-if="moveError" class="rm-state--err rm-inline-err" role="alert">{{ moveError }}</p>

      <div class="rm-scroll">
        <div ref="boardRef" class="rm-board" :style="{ gridTemplateRows: `auto repeat(${Math.max(cards.length, 1)}, auto)` }">
          <div
            v-for="(lane, li) in ROADMAP_LANES"
            :key="`bg-${lane.value}`"
            class="rm-lane-bg"
            :style="{ gridColumn: li + 1, gridRow: `1 / ${Math.max(cards.length, 1) + 2}`, '--lane': lane.color }"
          ></div>
          <header v-for="(lane, li) in ROADMAP_LANES" :key="lane.value" class="rm-lane-head" :style="{ gridColumn: li + 1, gridRow: 1, '--lane': lane.color }">
            <span class="rm-lane-dot"></span>
            <span class="rm-lane-title">{{ lane.label }}</span>
            <span class="rm-lane-count">{{ counts[lane.value] }}</span>
            <span class="rm-lane-hint">{{ lane.hint }}</span>
            <button v-if="editable" type="button" class="rm-lane-add" :aria-label="`Новая карточка на дорожке «${lane.label}»`" title="Новая карточка" @click="openNew(lane.value)">+</button>
          </header>

          <svg class="rm-links" :width="svgSize.w" :height="svgSize.h" aria-hidden="true">
            <defs>
              <marker :id="arrowId" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M0 0 10 5 0 10z" fill="var(--line-strong)" />
              </marker>
            </defs>
            <path v-for="p in paths" :key="p.key" :d="p.d" class="rm-link" :marker-end="`url(#${arrowId})`" />
          </svg>

          <template v-if="dragId !== null">
            <template v-for="(_, row) in cards" :key="`drop-${row}`">
              <div
                v-for="(lane, li) in ROADMAP_LANES"
                :key="`drop-${row}-${lane.value}`"
                class="rm-drop"
                :class="{ 'rm-drop--over': over === `${row}:${lane.value}` }"
                :style="{ gridColumn: li + 1, gridRow: row + 2, '--lane': lane.color }"
                @dragover.prevent="over = `${row}:${lane.value}`"
                @dragleave="over = over === `${row}:${lane.value}` ? '' : over"
                @drop.prevent="dropAt(row, lane.value)"
              ></div>
            </template>
          </template>

          <RoadmapCard
            v-for="(card, i) in cards"
            :key="card.id"
            :data-card-id="card.id"
            :card="card"
            :editable="editable"
            :first="i === 0"
            :last="i === cards.length - 1"
            :dragging="dragId === card.id"
            :style="{ gridColumn: laneIndex(card.lane) + 1, gridRow: i + 2 }"
            @open="openCard(card)"
            @lane="(step) => move(card, { lane: neighbourLane(card.lane, step) })"
            @step="(step) => move(card, { index: i + step })"
            @dragstart="dragId = card.id"
            @dragend="dragId = null; over = ''"
          />

          <div v-if="!cards.length" class="rm-empty" :style="{ gridColumn: '1 / -1', gridRow: 2 }">
            <template v-if="editable">Карта пока пуста. Карточки уроков появятся сами, а свою можно добавить кнопкой «Карточка».</template>
            <template v-else>Карта пока пуста.</template>
          </div>
        </div>
      </div>
    </template>

    <CardEditor ref="editorRef" :student-user-id="mode === 'tutor' ? partnerId : null" :editable="editable" :role="mode" />
  </section>
</template>

<script setup>
// Дорожная карта ученика: четыре дорожки, карточки — узлы одной линейной цепочки.
// Узел i стоит в строке i на колонке своей дорожки; стрелки соединяют соседние узлы.
// mode="tutor" — карта ученика partnerId (правка, если связь действует); mode="student" — карта у репетитора partnerId.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { UiIcon } from '../../components/index.js'
import RoadmapCard from './RoadmapCard.vue'
import CardEditor from './CardEditor.vue'
import { ROADMAP_LANES } from '../../../logic/constants/index.js'
import { loadStudentRoadmap, loadTutorRoadmap, moveRoadmapCard } from '../../../logic/actions/index.js'
import { useRoadmapStore } from '../../../logic/store/index.js'
import { laneIndex, neighbourLane } from '../../../logic/utils/index.js'

const props = defineProps({
  mode: { type: String, default: 'student', validator: (v) => ['tutor', 'student'].includes(v) },
  partnerId: { type: Number, required: true },
})

const store = useRoadmapStore()
const loading = ref(false)
const error = ref('')
const moveError = ref('')
const boardRef = ref(null)
const editorRef = ref(null)
const dragId = ref(null)
const over = ref('')
const paths = ref([])
const svgSize = ref({ w: 0, h: 0 })
const arrowId = `rm-arrow-${Math.random().toString(36).slice(2, 8)}`

const mapKey = computed(() => `${props.mode}:${props.partnerId}`)
const map = computed(() => (store.key === mapKey.value ? store.map : null))
const cards = computed(() => map.value?.cards || [])
const editable = computed(() => props.mode === 'tutor' && !!map.value?.can_edit)
const counts = computed(() => Object.fromEntries(ROADMAP_LANES.map((l) => [l.value, cards.value.filter((c) => c.lane === l.value).length])))
const ariaLabel = computed(() => (props.mode === 'tutor' ? 'Дорожная карта ученика' : 'Моя дорожная карта'))

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (props.mode === 'tutor') await loadTutorRoadmap(props.partnerId)
    else await loadStudentRoadmap(props.partnerId)
  } catch (e) {
    error.value = e.message || 'Не удалось загрузить карту'
  } finally {
    loading.value = false
  }
}

function openNew(lane) {
  editorRef.value?.open(null, lane)
}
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

// Стрелки между соседними узлами: от низа карточки к верху следующей.
function drawLinks() {
  const board = boardRef.value
  if (!board) return
  const box = board.getBoundingClientRect()
  svgSize.value = { w: board.scrollWidth, h: board.scrollHeight }
  const nodes = cards.value.map((c) => board.querySelector(`[data-card-id="${c.id}"]`))
  const next = []
  for (let i = 0; i + 1 < nodes.length; i++) {
    const a = nodes[i]?.getBoundingClientRect()
    const b = nodes[i + 1]?.getBoundingClientRect()
    if (!a || !b) continue
    const x1 = a.left + a.width / 2 - box.left
    const y1 = a.bottom - box.top
    const x2 = b.left + b.width / 2 - box.left
    const y2 = b.top - box.top - 2
    const bend = Math.max(8, (y2 - y1) / 2)
    next.push({ key: `${cards.value[i].id}-${cards.value[i + 1].id}`, d: `M${x1} ${y1} C${x1} ${y1 + bend} ${x2} ${y2 - bend} ${x2} ${y2}` })
  }
  paths.value = next
}

let observer = null
const redraw = () => nextTick(() => requestAnimationFrame(drawLinks))

watch(mapKey, load)
watch(cards, redraw, { deep: true })
watch(boardRef, (el, old) => {
  if (old && observer) observer.unobserve(old)
  if (el && observer) observer.observe(el)
  redraw()
})

onMounted(() => {
  if (typeof ResizeObserver !== 'undefined') observer = new ResizeObserver(redraw)
  if (boardRef.value && observer) observer.observe(boardRef.value)
  load()
})
onBeforeUnmount(() => observer?.disconnect())

defineExpose({ reload: load })
</script>

<style scoped>
.rm { display: grid; gap: 12px; min-width: 0; }
.rm-state { padding: 24px; text-align: center; color: var(--muted); }
.rm-state--err { color: var(--danger); }
.rm-inline-err { margin: 0; font-size: 13px; }
.rm-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.rm-note { margin: 0; font-size: 13px; color: var(--muted); }
.rm-bar .btn :deep(.ui-icon) { width: 16px; height: 16px; }
.rm-scroll { overflow-x: auto; padding-bottom: 4px; }
.rm-board {
  position: relative; display: grid; grid-template-columns: repeat(4, minmax(180px, 1fr));
  column-gap: 14px; row-gap: 22px; min-width: 780px; padding-bottom: 12px;
}
.rm-lane-bg {
  border-radius: var(--r-lg); background: color-mix(in srgb, var(--lane) 6%, transparent);
  border: 1px solid color-mix(in srgb, var(--lane) 18%, transparent); margin-bottom: -12px;
}
.rm-lane-head {
  position: sticky; top: 0; z-index: 2; display: grid; grid-template-columns: auto 1fr auto auto; align-items: center;
  column-gap: 8px; padding: 10px 12px 6px;
}
.rm-lane-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--lane); box-shadow: 0 0 0 3px color-mix(in srgb, var(--lane) 22%, transparent); }
.rm-lane-title { font-weight: 600; font-size: 14px; }
.rm-lane-count { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
.rm-lane-hint { grid-column: 2 / 4; font-size: 12px; color: var(--muted); }
.rm-lane-add {
  grid-row: 1; grid-column: 4; width: 24px; height: 24px; padding: 0; border: 1px solid var(--line); border-radius: 6px;
  background: transparent; color: var(--muted); font-size: 16px; line-height: 1; cursor: pointer;
}
.rm-lane-add:hover { color: var(--text); border-color: var(--lane); }
.rm-board > :deep(.rm-card) { margin: 0 8px; }
.rm-links { position: absolute; inset: 0; z-index: 0; pointer-events: none; overflow: visible; }
.rm-link { fill: none; stroke: var(--line-strong); stroke-width: 2; }
.rm-drop {
  z-index: 3; margin: 0 8px; min-height: 48px; border: 1px dashed color-mix(in srgb, var(--lane) 45%, transparent);
  border-radius: var(--r); background: color-mix(in srgb, var(--lane) 5%, transparent);
}
.rm-drop--over { border-style: solid; background: color-mix(in srgb, var(--lane) 18%, transparent); }
.rm-empty { z-index: 1; padding: 28px 16px; text-align: center; color: var(--muted); font-size: 14px; }
</style>
