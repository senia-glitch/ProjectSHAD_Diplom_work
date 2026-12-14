<template>
  <div v-if="offer" class="go" role="status" data-onb-offer>
    <span class="go-text"><b>Подсказка по шагам:</b> {{ offer.title }}. {{ offer.summary }}</span>
    <span class="go-btns">
      <button type="button" class="btn btn--pri btn--sm primary small" @click="onb.start(offer.key)">Показать</button>
      <button type="button" class="btn btn--gry btn--sm ghost small" @click="dismiss">Не сейчас</button>
    </span>
  </div>
</template>

<script setup>
// Ненавязчивое предложение на странице блока: первый непройденный сценарий,
// а если у блока несколько страниц — тот, что начинается на открытой.
// Исчезает, если результат уже есть в данных, сценарий пройден, скрыт или идёт сейчас.
// Вернуть скрытый сценарий можно из справки «?».
import { computed, onMounted, reactive, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useOnboarding } from '../../composables/index.js'
import { guideFor, guideStatus, pickOffer } from '../../composables/onboardingCatalog.js'

const props = defineProps({ block: { type: String, required: true } })
const onb = useOnboarding()
const route = useRoute()
const doneByData = reactive({})
const checked = reactive({})

const offer = computed(() => {
  if (onb.run.value) return null
  const open = onb.forBlock(props.block).filter((i) => checked[i.key] && guideStatus(i, doneByData[i.key]) === 'new')
  return pickOffer(open, route.path)
})

async function dismiss() {
  const key = offer.value?.key
  if (!key) return
  checked[key] = false
  try {
    await onb.setState(key, 'dismissed')
  } catch {
    checked[key] = true
  }
}

async function evaluate() {
  for (const i of onb.forBlock(props.block)) {
    if (checked[i.key] || i.state) continue
    const g = guideFor(i.key)
    doneByData[i.key] = g?.doneCheck ? await onb.check(g.doneCheck) : false
    checked[i.key] = true
  }
}

onMounted(evaluate)
// Список сценариев мог прийти позже страницы.
watch(() => onb.items.value.length, evaluate)
</script>

<style scoped>
.go {
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  border: 1px solid color-mix(in srgb, var(--accent) 45%, var(--line));
  background: color-mix(in srgb, var(--accent) 8%, var(--surface));
  border-radius: 12px; padding: 10px 14px; margin-bottom: 14px; font-size: 13px; line-height: 1.45;
}
.go-btns { display: flex; gap: 8px; }
</style>
