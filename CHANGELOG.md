# Журнал изменений (CHANGELOG)

## 2026-12-16 — Устойчивость клиента БРИЗ/Keycloak: timeout=60s и retry с backoff

### Изменено
- В `src/briz_client.py`:
  - Таймаут HTTP-запросов по умолчанию увеличен с `30` до `60` секунд (`BrizClient(..., timeout=60, max_retries=3)`).
  - Добавлены автоматические повторные попытки (до 3 попыток, паузы 3 и 7 сек) при сетевых сбоях, таймаутах (`TimeoutError`, `URLError`, `socket.timeout`, `HTTPException`) и временных HTTP-ошибках `429/500/502/503/504` как при входе через Keycloak (`login()`), так и при GET-запросах к API (`get_json()`).
  - При повторе `login()` очищается jar кук и заново запрашивается `/bff/login` для получения свежего OIDC `action_url`; при неверном пароле или клиентских ошибках (400/401/403/404) повтор не выполняется.
- Обновлены `PROJECT.md`, `API.md` и `CHANGELOG.md`.

## 2026-12-16 — Перевод WordPress-плагина в локальный режим (убран из Git)

### Изменено
- Папка `wordpress/`, `scripts/build_wp_plugin_zip.py` и `tests/wp_plugin_smoke.php` сняты с отслеживания Git (`git rm --cached`) и добавлены в `.gitignore` — файлы сохранены локально на диске, а в GitHub-репозитории остаётся только Python-генератор PDF.
- Удалён `.github/workflows/lint-wp-plugin.yml`.
- Обновлены `PROJECT.md`, `DEPLOY.md`, `NEXT-SESSION.md` и `CHANGELOG.md`.

## 2026-12-16 — Плагин WordPress v1.0.2: правки UI формы и подтверждение сквозного запуска P1

### Проверено
- Подтверждён полный сквозной сценарий **P1** на `https://life.burservis.ru`: плагин активирован, подключение к GitHub подтверждено, шорткод `[briz_audit_report]` запущен из интерфейса портала, PDF-отчёт сформирован в GitHub Actions и успешно доставлен на почту.

### Изменено
- В `wordpress/briz-audit-report/briz-audit-report.php` (версия `1.0.2` для сброса кэша стилей) и `readme.txt`:
  - Заголовок шага 1 изменён с `1. Раздел в БРИЗ` на `1. Выберите тип проверки` (обновлён также подзаголовок формы и сообщение валидации).
- В `wordpress/briz-audit-report/assets/form.css`:
  - Стили кнопки отправки (`.briz-report-card .briz-report-form button.briz-report-submit[type="submit"]`) изолированы от стилей темы WordPress: гарантировано выравнивание текста по центру (`display: flex`, `justify-content: center`, `align-items: center`), фиксированный фирменный фон `#ce0e2d` / `#ad0b25` (hover) / `#8f091e` (active) и белый текст `#ffffff` во всех состояниях.
- Пересобран POSIX-архив `wordpress/briz-audit-report.zip` через `python scripts/build_wp_plugin_zip.py`.
- Обновлены `NEXT-SESSION.md` и `CHANGELOG.md`.

## 2026-12-16 — Исправление упаковки WordPress-плагина (POSIX ZIP), усиление под PHP 8.5 и CI-проверки

### Исправлено
- Устранена причина сбоя активации плагина на Linux-сервере WordPress (`life.burservis.ru`): архив `wordpress/briz-audit-report.zip`, ранее собранный через PowerShell `Compress-Archive`, содержал Windows-обратные слэши `\` в сырых заголовках ZIP.
- Плагин `wordpress/briz-audit-report/briz-audit-report.php` обновлён до версии `1.0.1` (`Requires at least: 5.8`, совместимость с PHP 7.4–8.5.12):
  - добавлены защиты `defined()` для констант и `class_exists(..., false)` для класса от фатальной ошибки при повторном подключении файла;
  - инициализация перенесена на хук `plugins_loaded`;
  - обращение к `BRIZ_GITHUB_TOKEN` переведено на `constant('BRIZ_GITHUB_TOKEN')`;
  - добавлены строгие проверки типов (`is_string` / `is_scalar` / `is_object` / `get_permalink()`) в `sanitize_settings()`, `render_settings_page()`, `render_shortcode()`, `handle_test_connection()` и `handle_report_request()`;
  - CSS `briz-audit-report-form` теперь подключается и для неавторизованных пользователей (блок `.briz-report-auth-notice`);
  - в `assets/form.js` и встроенном JS страницы настроек разбор ответа переведён на безопасный `text()` + `try { JSON.parse(...) }` с выводом реального HTTP-кода ошибки сервера.
- В `wordpress/briz-audit-report/readme.txt` обновлён `Stable tag: 1.0.1`.

### Добавлено
- `scripts/build_wp_plugin_zip.py` — сборщик и бинарный верификатор (проверка LFH/CDH заголовков, Unix-прав `0755`/`0644`, LF-окончаний строк и отсутствия BOM) для `wordpress/briz-audit-report.zip`.
- `tests/wp_plugin_smoke.php` — автономный smoke-тест плагина (включая проверку двойного `require`, строгого режима `E_ALL` с конвертацией deprecation/warning в исключения и граничных входных данных).
- `.github/workflows/lint-wp-plugin.yml` — GitHub Actions workflow для синтаксической проверки `php -l` и smoke-теста на PHP `7.4`, `8.3` и `8.5`, а также проверки сборки POSIX ZIP.
- Обновлены `PROJECT.md`, `DEPLOY.md`, `NEXT-SESSION.md` и `CHANGELOG.md`.

## 2026-12-16 — Подтверждение работы GitHub Actions + SMTP и подготовка хендоффа

### Проверено и добавлено
- Подтверждён успешный живой запуск `.github/workflows/generate-report.yml`: авторизация в БРИЗ, генерация PDF и отправка письма через корпоративный Exchange по унифицированным секретам.
- Создан документ `NEXT-SESSION.md` со статусом, пулом задач (P1–P3), особенностями проекта и готовым стартовым промптом для новой сессии.
- Обновлён `PROJECT.md`.

## 2026-12-16 — Унификация имён SMTP-секретов с `cms-docs-agent`

### Изменено
- Переименованы SMTP-переменные в `generate-report.yml`, `src/config.py`, `.env.example`, `PROJECT.md` и `DEPLOY.md`: `SMTP_USERNAME` и `SMTP_FROM_ADDRESS` (с обратной совместимостью в `src/config.py` для старых имён `SMTP_USER`/`SMTP_FROM`).

## 2026-12-16 — Автоопределение TLS/SSL для SMTP и диагностика авторизации

### Изменено
- Удалены переменные `SMTP_USE_TLS` и `SMTP_USE_SSL` из `src/config.py`, `src/mailer.py`, `.github/workflows/generate-report.yml`, `.env.example`, `PROJECT.md` и `DEPLOY.md`.
- В `src/mailer.py`: реализовано автоматическое определение режима шифрования по порту (`465` → SSL, остальные → STARTTLS при поддержке сервером), добавлен fallback на 2-шаговый `AUTH LOGIN` (`initial_response_ok=False`) для совместимости с Exchange и безопасный вывод поддерживаемых методов `AUTH` в лог.
- В `src/config.py`: очистка случайных переводов строки (`\r\n`) в конце `SMTP_PASSWORD`.

## 2026-12-16 — Этап 2: GitHub Actions workflow, плагин WordPress и инструкция по развёртыванию

### Добавлено
- `.github/workflows/generate-report.yml` — workflow `workflow_dispatch` для запуска генерации PDF на GitHub-раннере (`ubuntu-latest`) и прямой отправки на email по SMTP (без сохранения артефактов на GitHub).
- Плагин WordPress `wordpress/briz-audit-report/` (и готовый архив `wordpress/briz-audit-report.zip`) для `life.burservis.ru`:
  - Шорткод `[briz_audit_report]` с формой выбора раздела, ввода номера и отображением получателя из профиля текущего пользователя WP.
  - Серверный REST-эндпоинт `/wp-json/briz-report/v1/request` (email берётся строго из сессии WP, поддержка белого списка доменов и защиты от частых повторов).
  - Страница настроек «Настройки → Отчёты БРИЗ» с проверкой подключения к GitHub (`/wp-json/briz-report/v1/test-connection`).
- `DEPLOY.md` — пошаговая инструкция по пушу в `cerikopik-v2/audit-report`, настройке секретов, выпуску Fine-grained PAT и установке плагина на WordPress.

### Изменено
- В `src/mailer.py` и `src/cli.py`: добавлена функция уведомления на почту при ошибке/ненайденной записи (`send_error_email`, флаг `--notify-error`), нормализация префиксов номера (`№`, `#`, `АУД-`) и параметр `--requester-name`.
- В `.gitignore`: добавлено исключение `wordpress/*.zip`.
- Обновлены `PROJECT.md` и `CHANGELOG.md`.

## 2026-12-16 — Бесшовный SSO-редирект для ссылок на вложения в PDF

### Исправлено
- В `src/models.py`: все ссылки на файлы теперь формируются через `/bff/login?redirect_uri=.../api/files/{fileId}` (вместо прямого `/api/files/{fileId}`), чтобы при клике по вложению из PDF в браузере без активной куки `briz.burworld.ru` не возникала ошибка `HTTP 401`, а срабатывал бесшовный SSO-вход Keycloak с переадресацией на файл.
- Обновлена документация: `API.md`, `PROJECT.md`, `CHANGELOG.md`.

## 2026-12-16 — Порядок блоков: «Подписи сторон» после Приложения 1

### Изменено
- В `templates/report.html`: секция «Приложение 1. Прикреплённые файлы проверки» перенесена перед блоком «Подписи сторон», чтобы подписи всегда завершали документ.
- Обновлена документация: `PROJECT.md`, `CHANGELOG.md`.

## 2026-12-16 — Вертикальные блоки целей/итогов и Приложение 1 для файлов проверки

### Изменено
- В `src/briz_client.py`: добавлена выгрузка прикреплённых файлов родительской записи (`GET /api/files?entityType=Audit|ManagerTool&entityId={id}`).
- В `src/models.py`: добавлено форматирование типа документа (`format_file_type`) и размера файла (`format_file_size`), а также дата загрузки в метаданных файлов.
- В `templates/report.html`:
  - Блоки «Цели проверки» и «Итоги / выводы» выстроены вертикально друг под другом на всю ширину страницы с поддержкой переноса длинного текста между страницами.
  - После раздела подписей добавлен блок **«Приложение 1. Прикреплённые файлы проверки»** с реестром файлов (№, кликабельная ссылка, тип, размер, дата загрузки) и ссылкой-якорем из раздела 1; при 6+ файлах приложение переносится на отдельную страницу, а заголовок и примечание не отрываются от таблицы (`break-after: avoid`).
- Обновлена документация: `API.md`, `PROJECT.md`, `CHANGELOG.md`.

## 2026-12-16 — Наименование проверок и компактный вывод участников

### Изменено
- В `src/models.py`: для обычных записей модуля `management-tools` заголовок отчёта изменён на «Отчёт по проверке № …», верхний колонтитул — на «Проверка № …» (для `audits` и «Протокола совещания» формулировки сохранены).
- В `templates/report.html`: «Участники», «Команда аудита» и «Ознакомляемые» вынесены в строку на всю ширину таблицы паспорта в виде компактных переносимых бейджей (`.people-list` / `.person-chip`) со счётчиком при наличии 2+ человек.

## 2026-12-16 — Визуальные правки PDF-отчёта и подключение логотипа

### Изменено
- Корпоративный логотип `Burservis_logo_cyr_white (1).png` перенесён в `assets/logo.png`.
- В `templates/report.html`:
  - Верхняя полоса шапки и нижняя разделительная линия заголовка оформлены в фирменном красном цвете `#ce0e2d` с белым логотипом слева и названием модуля справа; убрана прежняя текстовая заглушка `БРИЗ`.
  - Текст ссылки в шапке изменён на `Открыть запись в БРИЗ ↗`.
  - В метаданных несоответствий поле «Контролёр» заменено на «Контролирующее лицо».
  - Шапки карточек несоответствий переведены на приглушённый красный (`#F8E3E7` с акцентом `#ce0e2d`), а шапки таблиц планов действий оставлены синими (`#E8EEF5` / `#0F3A60`).

## 2026-12-16 — Этап 1: разведка API, документация и генератор PDF-отчётов

### Исследовано
- Проверена авторизация в БРИЗ (`https://briz.burworld.ru`) через Keycloak BFF (`/bff/login` → `keycloak.burworld.ru` → `/bff/callback`).
- Проанализирована OpenAPI-спецификация (`/swagger/v1/swagger.json`) и живые записи: аудит №3934, инструмент руководителя №10003 (с чек-листом) и протокол совещания №9531.
- Подтверждена структура вложений (`/api/files/{fileId}`) и фронтенд-маршрутов для ссылок из отчёта.

### Добавлено
- Документация проекта: `PROJECT.md`, `API.md`, `CHANGELOG.md`, `assets/README.md`.
- Конфигурация и зависимости: обновлены `.env.example` и `.env` (добавлены `BRIZ_SSL_VERIFY` и заготовка `SMTP_*`), добавлен `requirements.txt`.
- Модули Python в `src/`:
  - `src/config.py` — загрузка `.env` и переменных окружения;
  - `src/briz_client.py` — клиент Keycloak BFF + REST API БРИЗ с пагинацией;
  - `src/models.py` — нормализация данных, русификация статусов, обработка чек-листов и «Протокола совещания»;
  - `src/pdf_renderer.py` — автопоиск логотипа, рендер `Jinja2` + экспорт A4 PDF через `Playwright`;
  - `src/mailer.py` — прямая отправка PDF по SMTP;
  - `src/cli.py` — CLI-интерфейс запуска.
- Шаблон отчёта `templates/report.html` с паспортом проверки, ФИО участников, чек-листами, карточками несоответствий/причин/мероприятий, ссылками на вложения и блоком подписей.
