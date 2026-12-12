<template>
  <Teleport to="body">
    <div class="bh-overlay" @click.self="emit('close')">
      <div class="bh" role="dialog" aria-modal="true" aria-labelledby="bh-title" data-onb-help>
        <div class="bh-head">
          <h3 id="bh-title">{{ title }}: подсказки</h3>
          <button type="button" class="bh-x" aria-label="Закрыть" @click="emit('close')">×</button>
        </div>
        <p class="bh-lead">Сценарий ведёт по шагам прямо по интерфейсу: подсвечивает, куда нажать, и сам переходит дальше.</p>

        <div v-for="g in list" :key="g.key" class="bh-item">
          <div class="bh-item-head">
            <div>
              <div class="bh-item-title">{{ g.title }}</div>
              <div class="bh-item-sum">{{ g.summary }}</div>
            </div>
            <span class="bh-chip" :class="`bh-chip--${g.status}`">{{ STATUS[g.status] }}</span>
          </div>
          <div v-if="g.post" class="bh-post"><MarkdownView :source="g.post" /></div>
          <div class="bh-actions">
            <button v-if="running === g.key" type="button" class="btn btn--gry btn--sm ghost small" @click="stop">Остановить</button>
            <button v-else-if="g.status === 'done' || g.status === 'data'" type="button" class="btn btn--gry btn--sm ghost small" @click="begin(g.key, true)">Пройти снова</button>
            <button v-else type="button" class="btn btn--pri btn--sm primary small" @click="begin(g.key, false)">Пройти по шагам</button>
          </div>
        </div>
        <p v-if="!list.length" class="bh-empty">Для вашей роли в этом разделе подсказок пока нет.</p>

        <div v-if="tour" class="bh-foot">
          <button type="button" class="bh-tour" @click="emit('tour')">Обзор страницы: что где находится</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Справка блока по кнопке «?»: сценарии блока с прогрессом и постом владельца
// (пояснение и видео), запуск и повторное прохождение; обзор страницы — прежний тур.
import { computed, onMounted, reactive } from 'vue'
import MarkdownView from '../../components/MarkdownView.vue'
import { useEscapeKey, useOnboarding } from '../../composables/index.js'
import { guideFor, guideStatus } from '../../composables/onboardingCatalog.js'

const props = defineProps({
  block: { type: String, required: true },
  title: { type: String, required: true },
  tour: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'tour'])
const STATUS = { done: 'Пройден', data: 'Уже выполнен', dismissed: 'Скрыт', new: 'Не пройден' }

const onb = useOnboarding()
const doneByData = reactive({})
useEscapeKey(() => true, () => emit('close'))

const running = computed(() => onb.run.value?.key || null)
const list = computed(() => onb.forBlock(props.block)
  .filter((i) => guideFor(i.key))
  .map((i) => ({ ...i, status: guideStatus(i, doneByData[i.key]) })))

function begin(key, replay) {
  onb.start(key, { replay })
  emit('close')
}
function stop() {
  onb.stop()
}

onMounted(async () => {
  for (const i of onb.forBlock(props.block)) {
    const g = guideFor(i.key)
    if (g?.doneCheck) doneByData[i.key] = await onb.check(g.doneCheck)
  }
})
</script>

<style scoped>
.bh-overlay {
  position: fixed; inset: 0; z-index: 210; background: var(--overlay);
  display: flex; align-items: center; justify-content: center; padding: 16px;
}
.bh {
  background: var(--surface); color: var(--text); border: 1px solid var(--line-strong);
  border-radius: 14px; padding: 18px 20px; width: min(560px, 100%); max-height: 88vh; overflow-y: auto;
}
.bh-head { display: flex; justify-content: space-between; align-items: center; }
.bh-head h3 { margin: 0; font-size: 17px; }
.bh-x { background: none; border: none; cursor: pointer; color: var(--muted); font-size: 20px; line-height: 1; }
.bh-x:hover { color: var(--text); }
.bh-lead { font-size: 13px; color: var(--muted); margin: 6px 0 14px; line-height: 1.5; }
.bh-item { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
.bh-item-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.bh-item-title { font-weight: 600; font-size: 14px; }
.bh-item-sum { font-size: 13px; color: var(--muted); margin-top: 2px; line-height: 1.45; }
.bh-chip {
  flex: none; font-size: 11px; font-weight: 600; padding: 3px 8px; border-radius: 999px;
  background: var(--surface-2); color: var(--muted); white-space: nowrap;
}
.bh-chip--done, .bh-chip--data { color: var(--success, #2ea043); }
.bh-post { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--line); font-size: 14px; }
.bh-actions { display: flex; gap: 8px; margin-top: 10px; }
.bh-empty { font-size: 13px; color: var(--muted); }
.bh-foot { margin-top: 6px; }
.bh-tour {
  background: none; border: none; padding: 0; cursor: pointer;
  color: var(--accent); font-size: 13px; text-decoration: underline;
}
</style>
