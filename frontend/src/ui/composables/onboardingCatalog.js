// Каталог сквозных сценариев онбординга: шаги по экранам блоков.
// Сервер знает те же ключи (app/scenarios/onboarding/guides.py) и хранит прогресс
// и пост владельца; шаги и подсвечиваемые элементы живут здесь, рядом с интерфейсом.
//
// Шаг: { id, route: адрес или список адресов (подходит и вложенный путь),
//        sel: [селекторы — первый видимый], title, text, prefer,
//        until: { sel } | { signal } | { check }   — когда шаг выполнен,
//        skipIf: имя проверки   — при первом прохождении шаг уже сделан по данным,
//        ifMissing: id шага     — цель пропала (окно закрыли) — вернуться к шагу,
//        manual: true           — кнопка «Дальше»/«Готово» без действия }
// Элементы помечаются атрибутом data-onb: подсказки не зависят от вёрстки.
// Только основное в каждом блоке: очевидные действия сценариями не становятся.
import {
  loadBoards, loadMyPosts, loadStudentConfigurations, loadTutorConfigurations, requestTesting,
} from '../../logic/actions/index.js'
import { useRosterStore } from '../../logic/store/index.js'

async function tutorLinks() {
  await loadTutorConfigurations()
  return useRosterStore().configurations || []
}
async function studentLinks() {
  await loadStudentConfigurations()
  return useRosterStore().configurations || []
}
const active = (links) => links.some((c) => c.status !== 'PENDING')

// Проверки по реальным данным: шаг засчитывается, если результат уже есть.
export const CHECKS = {
  tutorHasLink: async () => (await tutorLinks()).length > 0,
  tutorHasActiveLink: async () => active(await tutorLinks()),
  studentHasLink: async () => (await studentLinks()).length > 0,
  studentHasActiveLink: async () => active(await studentLinks()),
  tutorHasBoard: async () => (await loadBoards('tutor')).mine.length > 0,
  studentHasBoard: async () => (await loadBoards('student')).joined.length > 0,
  tutorHasPost: async () => ((await loadMyPosts()).items || []).length > 0,
  tutorHasTest: async () => ((await requestTesting('/teacher/tests')).items || []).length > 0,
  studentHasResult: async () => ((await requestTesting('/student/results')).items || []).length > 0,
}

export const BLOCKS = {
  students: { route: '/students', title: 'Ученики' },
  tutors: { route: '/tutors', title: 'Репетиторы' },
  schedule: { route: '/schedule', title: 'Расписание' },
  roadmap: { route: '/roadmap', title: 'Дорожная карта' },
  messages: { route: '/messages', title: 'Сообщения' },
  boards: { route: '/boards', title: 'Доски' },
  testing: { route: '/testing', title: 'Тесты' },
  blog: { route: '/blog', title: 'Блог' },
  finance: { route: '/payments', title: 'Финансы' },
  settings: { route: '/settings', title: 'Настройки' },
}

export const GUIDES = {
  // ---------- репетитор ----------
  'students.link': {
    block: 'students',
    doneCheck: 'tutorHasActiveLink',
    steps: [
      {
        id: 'add', route: '/students', sel: ['[data-onb="students-add"]'], prefer: 'bottom',
        title: 'Добавьте ученика по личному коду',
        text: 'Код ученик видит в разделе «Репетиторы» (и в профиле) — попросите его прислать код. Затем нажмите «Добавить ученика».',
        until: { sel: '[data-onb="students-code"]' }, skipIf: 'tutorHasLink',
      },
      {
        // Подсвечиваем окно целиком: подсказка встаёт рядом и не закрывает кнопки окна.
        id: 'code', route: '/students', sel: ['[data-onb="students-add-dialog"]'], prefer: 'right',
        title: 'Введите код и отправьте заявку',
        text: 'Код выглядит как IND-AB12CD34. После «Добавить» ученик получит заявку и уведомление.',
        until: { signal: 'students:link-sent' }, skipIf: 'tutorHasLink', ifMissing: 'add',
      },
      {
        id: 'wait', route: '/students', sel: ['[data-onb="students-pending"]', '[data-onb="students-list"]'], prefer: 'left',
        title: 'Дождитесь ответа ученика',
        text: 'Связь заработает, когда ученик подтвердит заявку, — вам придёт уведомление. Подсказку можно закрыть: в «?» сценарий продолжится с этого шага.',
        until: { check: 'tutorHasActiveLink' }, skipIf: 'tutorHasActiveLink',
      },
      {
        // Пока открыта форма, подсвечена она сама — подсказка встаёт сбоку и не закрывает поля.
        id: 'terms', route: '/students',
        sel: ['[data-onb="students-edit"]', '[data-onb="students-edit-form"]', '[data-onb="students-list"]'], prefer: 'left',
        title: 'Задайте условия занятий',
        text: 'Выберите ученика и нажмите «Редактировать»: ставка, скидка, ссылка на урок, самозапись — затем «Сохранить». Если ничего не менять, действуют значения из «Настроек».',
        until: { signal: 'students:terms-saved' }, manual: true,
      },
    ],
  },
  'schedule.create_lesson': {
    block: 'schedule',
    steps: [
      {
        id: 'open', route: '/schedule', sel: ['[data-onb="lesson-add"]', '[data-onb="lesson-creator"]'], prefer: 'left',
        title: 'Откройте форму урока',
        text: 'Уроки создаются в панели «Создать урок» рядом с сеткой: нажмите «Добавить урок». Сначала переключите вид на «Неделя», если открыт календарь.',
        until: { sel: '[data-onb="lesson-form"]' },
      },
      {
        id: 'fill', route: '/schedule', sel: ['[data-onb="lesson-creator"]'], prefer: 'left',
        title: 'Время, повтор и ученик',
        text: '«По дням недели» — регулярные уроки на несколько недель, «По дате» — разовые. Выберите ученика или включите «Групповой». Полосатые блоки на сетке — черновик. Затем «Создать».',
        until: { signal: 'schedule:lessons-created' },
      },
      {
        id: 'result', route: '/schedule', sel: ['[data-onb="schedule-grid"]'], prefer: 'top',
        title: 'Урок в расписании',
        text: 'Ученик видит урок у себя и получает уведомление. Нажмите на урок — в панели «Информация» участники, перенос и удаление.',
        manual: true,
      },
    ],
  },
  'schedule.booking_windows': {
    block: 'schedule',
    steps: [
      {
        id: 'open', route: '/bookings', sel: ['[data-onb="booking-creator"]'], prefer: 'left',
        title: 'Откройте окна для самозаписи',
        text: 'Бронь — время, в которое ученики сами записываются на урок. Нажмите на сетку в нужный час или «+» в панели «Создать бронь».',
        until: { sel: '[data-onb="booking-form"]' },
      },
      {
        id: 'fill', route: '/bookings', sel: ['[data-onb="booking-creator"]'], prefer: 'left',
        title: 'Кому и когда',
        text: 'Задайте дни и часы. Можно открыть время всем ученикам или только выбранным. Затем «Создать».',
        until: { signal: 'bookings:created' },
      },
      {
        id: 'result', route: '/bookings', sel: ['[data-onb="booking-grid"]'], prefer: 'top',
        title: 'Ученики видят свободные окна',
        text: 'В «Расписании» ученика окна подсвечены — он выбирает время и записывается. Подтверждать ли запись, решает настройка ученика в «Ученики».',
        manual: true,
      },
    ],
  },
  'schedule.run_lesson': {
    block: 'schedule',
    steps: [
      {
        id: 'pick', route: ['/upcoming', '/lessons'], sel: ['[data-onb="upcoming-open"]', '[data-onb="upcoming-list"]'], prefer: 'bottom',
        title: 'Откройте урок',
        text: 'Здесь уроки на неделю вперёд. «Открыть урок» — страница занятия.',
        until: { sel: '[data-onb="lesson-join"]' },
      },
      {
        id: 'join', route: ['/upcoming', '/lessons'], sel: ['[data-onb="lesson-join"]'], prefer: 'bottom',
        title: 'Вход на занятие',
        text: 'Ссылка на звонок и доска урока — здесь. У каждого урока своя доска, ученик входит в неё без кода.',
        manual: true,
      },
      {
        id: 'summary', route: ['/upcoming', '/lessons'], sel: ['[data-onb="lesson-summary"]', '[data-onb="lesson-join"]'], prefer: 'top',
        title: 'Итог урока',
        text: 'После занятия запишите итог: что прошли и что задано. Ученик увидит его на странице урока.',
        manual: true,
      },
    ],
  },
  'roadmap.homework': {
    block: 'roadmap',
    steps: [
      {
        id: 'student', route: ['/students', '/roadmap'], sel: ['[data-onb="students-list"]'], prefer: 'right',
        title: 'Выберите ученика',
        text: 'Дорожная карта — в карточке ученика.',
        until: { sel: '[data-onb="students-tab-roadmap"], [data-onb="roadmap-homework"]' },
      },
      {
        id: 'tab', route: ['/students', '/roadmap'], sel: ['[data-onb="students-tab-roadmap"]'], prefer: 'bottom',
        title: 'Откройте «Дорожную карту»',
        text: 'Карта — путь ученика по дорожкам от «Входящих» до «Пройдено»: уроки, задания, тесты и заметки.',
        until: { sel: '[data-onb="roadmap-homework"]' }, ifMissing: 'student',
      },
      {
        id: 'new', route: ['/students', '/roadmap'], sel: ['[data-onb="roadmap-homework"]'], prefer: 'bottom',
        title: 'Добавьте задание',
        text: '«Задание» — карточка с текстом и сроком.',
        until: { sel: '[data-onb="card-editor"]' }, ifMissing: 'tab',
      },
      {
        id: 'save', route: ['/students', '/roadmap'], sel: ['[data-onb="card-editor"]'], prefer: 'right',
        title: 'Текст и срок',
        text: 'Опишите задание, поставьте срок, при желании привяжите урок или тест — и «Создать». Ученик отметит выполнение, вам придёт уведомление.',
        until: { signal: 'roadmap:card-saved' }, ifMissing: 'new',
      },
    ],
  },
  'messages.write': {
    block: 'messages',
    steps: [
      {
        id: 'dialog', route: '/messages', sel: ['[data-onb="dialogs"]'], prefer: 'right',
        title: 'Выберите собеседника',
        text: 'Диалоги появляются сами — со всеми, с кем у вас есть связь.',
        until: { sel: '[data-onb="chat-form"]' },
      },
      {
        id: 'send', route: '/messages', sel: ['[data-onb="chat-form"]'], prefer: 'top',
        title: 'Напишите сообщение',
        text: 'Собеседник получит его сразу, а если не в сети — увидит счётчик в шапке. Переписка с учеником есть и в его карточке, вкладка «Чат».',
        until: { signal: 'chat:sent' }, manual: true,
      },
    ],
  },
  'boards.create': {
    block: 'boards',
    doneCheck: 'tutorHasBoard',
    steps: [
      {
        id: 'create', route: '/boards', sel: ['[data-onb="boards-create"]'], prefer: 'bottom',
        title: 'Создайте доску',
        text: 'Свободная доска — для занятий вне расписания. Название и свой код — по желанию. Для урока по расписанию доска уже есть в карточке урока.',
        until: { sel: '#toolbar' },
      },
      {
        // Кнопка появляется после подключения к доске; до того подсвечена панель доски.
        id: 'invite', route: '/boards', sel: ['#invite-dialog[open] form', '#invite-btn', '.board-bar'], prefer: 'bottom',
        title: 'Пригласите ученика',
        text: 'Код и ссылка — в окне «Пригласить»: после создания оно открывается само, потом — кнопкой в панели доски. Ученик вводит код на своей странице «Доски».',
        manual: true,
      },
      {
        id: 'tools', route: '/boards', sel: ['#toolbar'], prefer: 'right',
        title: 'Рисуйте вместе',
        text: 'Инструменты — здесь; всё сохраняется само. Скриншот или картинку вставьте через Ctrl+V; «Выделение» двигает, масштабирует и делает прозрачными любые объекты. В меню «Файл доски» — выгрузка и картинка PNG.',
        manual: true,
      },
    ],
  },
  'testing.create': {
    block: 'testing',
    doneCheck: 'tutorHasTest',
    steps: [
      {
        id: 'new', route: '/testing', sel: ['[data-onb="testing-create"]'], prefer: 'bottom',
        title: 'Создайте тест',
        text: 'Тест собирается из заданий разных типов: выбор, ввод ответа, соответствие, развёрнутый ответ.',
        until: { sel: '[data-onb="testing-editor"]' },
      },
      {
        id: 'tasks', route: '/testing', sel: ['[data-onb="testing-add-task"]'], prefer: 'top',
        title: 'Добавьте задания и сохраните',
        text: 'Задания с правильным ответом проверяются сами, развёрнутые — вами. Пороги оценок — над списком заданий. Затем «Сохранить» вверху.',
        until: { sel: '[data-onb="testing-access"]' },
      },
      {
        id: 'access', route: '/testing', sel: ['[data-onb="testing-access"]'], prefer: 'top',
        title: 'Откройте доступ ученику',
        text: 'Включите переключатель у ученика — он получит уведомление, тест появится в его «Тестах».',
        until: { signal: 'testing:access-opened' }, manual: true,
      },
      {
        id: 'results', route: '/testing', sel: ['[data-onb="testing-results"]'], prefer: 'top',
        title: 'Проверьте результат',
        text: 'Попытки учеников появятся здесь. Откройте попытку, поставьте оценку и комментарий — ученик получит уведомление.',
        manual: true,
      },
    ],
  },
  'blog.publish': {
    block: 'blog',
    doneCheck: 'tutorHasPost',
    steps: [
      {
        id: 'new', route: '/blog/manage', sel: ['[data-onb="blog-new"]'], prefer: 'bottom',
        title: 'Новая запись',
        text: 'Блог — ваша страница для учеников и гостей сайта: подход к занятиям, материалы, новости.',
        until: { sel: '[data-onb="blog-editor"]' },
      },
      {
        id: 'write', route: '/blog/manage', sel: ['[data-onb="blog-editor"]'], prefer: 'right',
        title: 'Заголовок и текст',
        text: 'Текст в Markdown: панель кнопок, картинки и видео по ссылке. Предпросмотр — рядом с редактором.',
        manual: true,
      },
      {
        id: 'publish', route: '/blog/manage', sel: ['[data-onb="blog-publish"]'], prefer: 'bottom',
        title: 'Опубликуйте',
        text: '«Опубликовать» — запись увидят все. Черновик видите только вы. Под записью ученики оставляют комментарии, вы отвечаете.',
        until: { signal: 'blog:published' },
      },
    ],
  },
  'finance.payments': {
    block: 'finance',
    steps: [
      {
        id: 'filters', route: '/payments', sel: ['[data-onb="payments-filters"]'], prefer: 'bottom',
        title: 'Период и ученик',
        text: 'Выберите период и ученика. В реестр за этот период входят и запланированные уроки. Сумма зависит от длительности урока и условий участия ученика.',
        manual: true,
      },
      {
        id: 'toggle', route: '/payments', sel: ['[data-onb="payments-toggle"]', '[data-onb="payments-empty"]'], prefer: 'left',
        title: 'Отметьте оплату',
        text: 'Когда ученик заплатит, нажмите «Не оплачено». Статус изменится на «Оплачено», итоги пересчитаются, а ученик увидит изменение в «Уведомлениях».',
        until: { signal: 'payments:toggled' }, manual: true,
      },
      {
        id: 'summary', route: '/payments', sel: ['[data-onb="payments-summary"]'], prefer: 'bottom',
        title: 'Собрано и долг',
        text: 'Итоги за период; ниже — по каждому ученику. Динамика и отчёты — «Финансы → Статистика».',
        manual: true,
      },
    ],
  },
  'settings.defaults': {
    block: 'settings',
    steps: [
      {
        id: 'pay', route: '/settings', sel: ['[data-onb="settings-pay"]'], prefer: 'top',
        title: 'Ставка для новых учеников',
        text: 'Ставка и скидка отсюда подставляются каждому новому ученику. Поменять для одного — в «Ученики».',
        manual: true,
      },
      {
        id: 'links', route: '/settings', sel: ['[data-onb="settings-links"]'], prefer: 'top',
        title: 'Ссылка на занятия',
        text: 'Ссылка на звонок (Телемост, Zoom и т. п.) появится в каждом уроке нового ученика.',
        manual: true,
      },
      {
        id: 'students', route: '/settings', sel: ['[data-onb="settings-students"]'], prefer: 'top',
        title: 'Что могут ученики',
        text: 'Самозапись в свободные окна, нужно ли ваше подтверждение, за сколько часов можно записаться и отменить урок.',
        manual: true,
      },
      {
        id: 'save', route: '/settings', sel: ['[data-onb="settings-save"]'], prefer: 'top',
        title: 'Сохраните',
        text: 'Изменения действуют для новых учеников; у текущих условия меняются в их карточках.',
        until: { signal: 'settings:saved' }, manual: true,
      },
    ],
  },

  // ---------- ученик ----------
  'tutors.link': {
    block: 'tutors',
    doneCheck: 'studentHasActiveLink',
    steps: [
      {
        id: 'code', route: '/tutors', sel: ['[data-onb="tutors-code"]', '[data-onb="tutors-add"]'], prefer: 'bottom',
        title: 'Сообщите код репетитору',
        text: 'Репетитор отправит заявку по вашему коду — она появится здесь. Или добавьте репетитора сами по его коду: «Добавить репетитора».',
        until: { check: 'studentHasLink' }, skipIf: 'studentHasLink',
      },
      {
        id: 'answer', route: '/tutors', sel: ['[data-onb="tutors-pending"]', '[data-onb="tutors-list"]'], prefer: 'left',
        title: 'Ответьте на заявку',
        text: 'Заявку от репетитора откройте в списке и нажмите «Принять». Если заявку отправили вы — дождитесь ответа, придёт уведомление.',
        until: { check: 'studentHasActiveLink' }, skipIf: 'studentHasActiveLink',
      },
      {
        id: 'terms', route: '/tutors', sel: ['[data-onb="tutors-detail"]', '[data-onb="tutors-list"]'], prefer: 'left',
        title: 'Условия занятий',
        text: 'Ставку, ссылки на урок и самозапись задаёт репетитор — они видны в карточке. Уроки и свободные окна — в «Расписании».',
        manual: true,
      },
    ],
  },
  'schedule.book': {
    block: 'schedule',
    steps: [
      {
        id: 'windows', route: '/schedule', sel: ['[data-onb="schedule-grid"]'], prefer: 'top',
        title: 'Свободные окна репетитора',
        text: 'Цветные блоки на сетке недели — время, когда можно записаться. Листайте недели стрелками. Если окон нет — репетитор ещё не открыл время.',
        manual: true,
      },
      {
        id: 'open', route: '/schedule', sel: ['[data-onb="lesson-add"]', '[data-onb="lesson-creator"]'], prefer: 'left',
        title: 'Запишитесь',
        text: 'Нажмите «Записаться на урок».',
        until: { sel: '[data-onb="lesson-form"]' },
      },
      {
        id: 'fill', route: '/schedule', sel: ['[data-onb="lesson-creator"]'], prefer: 'left',
        title: 'Репетитор и время',
        text: 'Выберите репетитора, день и время внутри окна — и «Записаться». Если репетитор подтверждает запись, урок появится после его ответа.',
        until: { signal: 'schedule:lessons-created' },
      },
    ],
  },
  'schedule.join_lesson': {
    block: 'schedule',
    steps: [
      {
        id: 'pick', route: ['/upcoming', '/lessons'], sel: ['[data-onb="upcoming-open"]', '[data-onb="upcoming-list"]'], prefer: 'bottom',
        title: 'Откройте урок',
        text: 'Здесь уроки на неделю вперёд. «Открыть урок» — страница занятия.',
        until: { sel: '[data-onb="lesson-join"]' },
      },
      {
        id: 'join', route: ['/upcoming', '/lessons'], sel: ['[data-onb="lesson-join"]'], prefer: 'bottom',
        title: 'Вход на занятие',
        text: 'Ссылка на звонок появится перед началом урока. Доска урока открывается отсюда же — без кода.',
        manual: true,
      },
      {
        id: 'after', route: ['/upcoming', '/lessons'], sel: ['[data-onb="lesson-summary"]', '[data-onb="lesson-join"]'], prefer: 'top',
        title: 'После урока',
        text: 'Здесь появится итог от репетитора. Отменить урок можно здесь же или в «Ближайших уроках», пока не прошёл срок отмены.',
        manual: true,
      },
    ],
  },
  'roadmap.homework_done': {
    block: 'roadmap',
    steps: [
      {
        id: 'list', route: '/roadmap', sel: ['[data-onb="homework-list"]', '[data-onb="roadmap-board"]'], prefer: 'bottom',
        title: 'Ваши задания',
        text: 'Задания от репетиторов со сроками. Откройте задание.',
        until: { sel: '[data-onb="card-editor"]' },
      },
      {
        id: 'done', route: '/roadmap', sel: ['[data-onb="homework-done"]', '[data-onb="card-editor"]'], prefer: 'right',
        title: 'Отметьте выполнение',
        text: 'Сделали — «Выполнил», можно с комментарием. Репетитор получит уведомление.',
        until: { signal: 'roadmap:homework-done' }, ifMissing: 'list',
      },
    ],
  },
  'messages.write_tutor': {
    block: 'messages',
    steps: [
      {
        id: 'dialog', route: '/messages', sel: ['[data-onb="dialogs"]'], prefer: 'right',
        title: 'Выберите репетитора',
        text: 'Диалоги появляются сами — со всеми репетиторами, с которыми у вас есть связь.',
        until: { sel: '[data-onb="chat-form"]' },
      },
      {
        id: 'send', route: '/messages', sel: ['[data-onb="chat-form"]'], prefer: 'top',
        title: 'Напишите сообщение',
        text: 'Репетитор получит его сразу, а если не в сети — увидит счётчик в шапке.',
        until: { signal: 'chat:sent' }, manual: true,
      },
    ],
  },
  'boards.join': {
    block: 'boards',
    doneCheck: 'studentHasBoard',
    steps: [
      {
        id: 'code', route: '/boards', sel: ['[data-onb="boards-join"]'], prefer: 'bottom',
        title: 'Войдите по коду',
        text: 'Код доски сообщает репетитор. Доска урока по расписанию открывается со страницы урока — без кода.',
        until: { sel: '#toolbar' },
      },
      {
        id: 'tools', route: '/boards', sel: ['#toolbar'], prefer: 'right',
        title: 'Рисуйте вместе',
        text: 'Инструменты — здесь, рядом чат доски. Скриншот вставляется через Ctrl+V, «Выделение» двигает и масштабирует объекты. Доска попадёт в «Мои доски», код вводить больше не нужно.',
        manual: true,
      },
    ],
  },
  'testing.take': {
    block: 'testing',
    doneCheck: 'studentHasResult',
    steps: [
      {
        id: 'pick', route: '/testing', sel: ['[data-onb="testing-available"]', '[data-onb="testing-empty"]'], prefer: 'bottom',
        title: 'Выберите тест',
        text: 'Здесь тесты, которые открыл репетитор. «Начать» — к заданиям.',
        until: { sel: '[data-onb="testing-submit"]' },
      },
      {
        id: 'submit', route: '/testing', sel: ['[data-onb="testing-submit"]'], prefer: 'top',
        title: 'Ответьте и отправьте',
        text: '«Завершить тест» отправляет ответы — после этого их не изменить.',
        until: { sel: '[data-onb="testing-my-result"]' },
      },
      {
        id: 'result', route: '/testing', sel: ['[data-onb="testing-my-result"]'], prefer: 'bottom',
        title: 'Результат',
        text: 'Баллы за автопроверку — сразу. Развёрнутые ответы проверит репетитор — придёт уведомление. Все попытки — «Мои результаты».',
        manual: true,
      },
    ],
  },
  'blog.comment': {
    block: 'blog',
    steps: [
      {
        id: 'open', route: '/blog', sel: ['[data-onb="blog-feed"]'], prefer: 'right',
        title: 'Записи репетиторов',
        text: 'Откройте запись — под ней обсуждение.',
        until: { sel: '[data-onb="blog-comment-form"]' },
      },
      {
        id: 'comment', route: '/blog', sel: ['[data-onb="blog-comment-form"]'], prefer: 'top',
        title: 'Задайте вопрос',
        text: 'Комментарий видят все читатели; автор записи может ответить.',
        until: { signal: 'blog:commented' }, manual: true,
      },
    ],
  },
}

export function guideFor(key) {
  return GUIDES[key] || null
}

export function stepIndex(guide, id) {
  return guide ? guide.steps.findIndex((s) => s.id === id) : -1
}

// Шаг относится к адресу: точное совпадение или вложенная страница (/messages/12, /boards/abc).
export function onStepRoute(step, path) {
  const routes = Array.isArray(step?.route) ? step.route : [step?.route]
  return routes.some((r) => r && (path === r || path.startsWith(`${r}/`)))
}

// Предложение на странице блока: сценарий, который начинается на открытой странице,
// иначе первый из непройденных (у блока «Расписание» несколько страниц).
export function pickOffer(open, path) {
  const here = open.find((i) => {
    const first = guideFor(i.key)?.steps?.[0]
    return !!first && onStepRoute(first, path)
  })
  return here || open[0] || null
}

export function stepHome(step) {
  return Array.isArray(step?.route) ? step.route[0] : step?.route
}

// Первый подходящий видимый элемент шага.
export function findTarget(step, doc = document) {
  for (const sel of step?.sel || []) {
    for (const el of doc.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect()
      if (r.width || r.height) return el
    }
  }
  return null
}

// Сценарий выполнен: отмечен пройденным или результат уже есть в данных.
export function guideStatus(item, doneByData) {
  if (item?.state === 'done') return 'done'
  if (doneByData) return 'data'
  if (item?.state === 'dismissed') return 'dismissed'
  return 'new'
}
