# API БРИЗ (`briz.burworld.ru`) — справочник интеграции

Документ фиксирует проверенную структуру авторизации, REST-эндпоинтов, ссылок и справочных значений системы **БРИЗ**.

## 1. Авторизация (Keycloak BFF)

БРИЗ использует паттерн Backend-for-Frontend (BFF) с сессионными `HttpOnly`-куками и внешним провайдером **Keycloak** (`keycloak.burworld.ru`, realm `master`, `client_id=briz`):

1. `GET https://briz.burworld.ru/bff/login?redirect_uri=https://briz.burworld.ru/`
   - Сервер перенаправляет на страницу входа Keycloak с PKCE (`code_challenge`, `state`) и выдаёт HTML-форму `<form id="kc-form-login" action="...">`.
2. `POST <action_url>` (`application/x-www-form-urlencoded`)
   - Поля: `username`, `password`, `credentialId=""`.
   - При успехе Keycloak редиректит обратно на `/bff/callback` → `/`, устанавливая сессионную куку на `briz.burworld.ru`.
3. `GET https://briz.burworld.ru/bff/user`
   - Возвращает JSON профиля (`id`, `username`, `email`, `fullName`, `roles`) — используется для проверки валидности сессии.

> **Устойчивость клиента (`src/briz_client.py`):** используется `timeout=60` сек и до 3 попыток (`max_retries=3`, паузы 3 и 7 сек) при сетевых сбоях, таймаутах и временных кодах HTTP `429/500/502/503/504`. Перед каждой повторной попыткой входа куки очищаются (`_cookie_jar.clear()`), чтобы получить свежие OIDC `state` и `action_url`.

## 2. Основные REST-эндпоинты (GET)

OpenAPI-спецификация доступна авторизованному пользователю по адресу `GET /swagger/v1/swagger.json`.

### Аудиты (`audits`)
- Поиск по номеру: `GET /api/audits?Search={number}&Limit=50` → точное совпадение по `str(item["number"]) == str(number)`.
- Карточка аудита: `GET /api/audits/{id}`
  - Ключевые поля: `id`, `number`, `status`, `checkTypeName`, `qualityOrSafety`, `departmentName`, `locationType`, `locationName`, `organizationName`, `startDate`, `endDate`, `goals`, `results`, `leadAuditor {id, name}`, `team [{id, name}]`, `createdBy {id, name}`, `notifiedEmployees`.
- Чек-листы аудита: `GET /api/audits/{auditId}/checklists?Page=1&Limit=100`
  - Поля элемента: `id`, `checklistId`, `checklistName`, `status`, `startedAt`, `finishedAt`, `progress {answered, total, nonConformances, nonConformancePercent}`.

### Инструменты для руководителей (`management-tools`)
- Поиск по номеру: `GET /api/management-tools?Search={number}&Limit=50` → точное совпадение по `str(item["number"]) == str(number)`.
- Карточка инструмента: `GET /api/management-tools/{id}`
  - Ключевые поля: `id`, `number`, `status`, `checkTypeName`, `qualityOrSafety`, `departmentName`, `departmentLevel2Name`, `locationType`, `locationName`, `organizationName`, `startDate`, `endDate`, `goals`, `results`, `initiator {id, name}`, `participants [{id, name}]`, `meetingTopicName`, `createdBy {id, name}`, `notifiedEmployees`.
- Чек-листы инструмента: `GET /api/management-tools/{managerToolId}/checklists?page=1&limit=100`.

### Несоответствия (`non-conformances`)
- Список по проверке:
  - для аудитов: `GET /api/non-conformances?AuditId={id}&Page=1&Limit=100`
  - для инструментов: `GET /api/non-conformances?ManagerToolId={id}&Page=1&Limit=100`
- Детальная карточка: `GET /api/non-conformances/{ncId}`
  - Ключевые поля: `id`, `number` (напр. `НС-2026-14946`), `status`, `classificationName`, `repeatability`, `description`, `detectedAt`, `closedAt`, `detectedByName`, `detectedByAdditionalName`, `supervisorName`, `departmentName`, `questionText`, `internalDocs`, `externalDocs`, `files [{id, fileName}]`, `causesCount`, `actionPlansCount`.

### Причины несоответствий (`reasons`)
- Список по несоответствию: `GET /api/reasons?NonConformanceId={ncId}&Page=1&Limit=100`
  - Ключевые поля: `id`, `number` (напр. `ПР-2026-19094`), `rootCauseCategoryName`, `rootCauseName`, `isEmployeeViolation`, `employeeName`, `disciplinaryActionType`, `compensationStatus`, `compensationAmount`.
- Детальная карточка (дополнительно содержит `customRootCause`, `createdByName`): `GET /api/reasons/{reasonId}`.

### Планы корректирующих мероприятий (`action-plans`)
- Список по проверке:
  - для аудитов: `GET /api/action-plans?AuditId={id}&Page=1&Limit=100`
  - для инструментов: `GET /api/action-plans?ManagerToolId={id}&Page=1&Limit=100`
  - Важно: `ManagerToolId` возвращает как мероприятия, привязанные через несоответствия (`nonConformanceId != null`, `nonConformanceManagerToolId == id`), так и прямые мероприятия (напр. в протоколе совещания: `managerToolId == id`, `nonConformanceId == null`).
- Детальная карточка: `GET /api/action-plans/{apId}`
  - Ключевые поля: `id`, `number` (напр. `ПД-2026-38159`), `nonConformanceId`, `managerToolId`, `status`, `description`, `completionDescription`, `responsibleName`, `responsibleAdditionalName`, `startedAt`, `dueTo`, `completedAt`, `confirmedAt`, `completedByName`, `confirmedByName`, `comments`, `files [{id, fileName}]`.

### Файлы и вложения (`files`)
- Файлы родительской записи (проверки):
  - для аудитов: `GET /api/files?entityType=Audit&entityId={id}`
  - для инструментов руководителей: `GET /api/files?entityType=ManagerTool&entityId={id}`
  - Ответ (`FileModel[]`): `id`, `name`, `url` (внутренний MinIO), `size` (байты), `mimeType`, `createdAt`, `createdBy`.
- Прямая ссылка на скачивание/просмотр через БРИЗ: `GET /api/files/{fileId}` (без активной сессии `briz.burworld.ru` возвращает `HTTP 401`).
- В PDF все ссылки на файлы оборачиваются в `https://briz.burworld.ru/bff/login?redirect_uri=https%3A%2F%2Fbriz.burworld.ru%2Fapi%2Ffiles%2F{fileId}`, чтобы при клике в браузере автоматически срабатывал SSO-вход Keycloak без ошибки 401. Для файлов родительской записи ссылки вынесены в отдельную таблицу «Приложение 1».

## 3. Веб-маршруты интерфейса БРИЗ (ссылки для отчёта)

- Аудит: `/audits/{id}`
- Инструмент для руководителей: `/management-tools/{id}`
- Чек-лист аудита: `/audits/{auditId}/checklists/{checklistRecordId}`
- Чек-лист инструмента: `/management-tools/{mtId}/checklists/{checklistRecordId}`
- Несоответствие: `/non-conformances/{ncId}`
- Причина: `/causes/{reasonId}`
- План действий: `/plans/{apId}`

## 4. Специальный случай: «Протокол совещания»

- Определяется по `checkTypeName == "Протокол совещания"` в модуле `management-tools`.
- У протокола `nonConformancesCount: null`, несоответствия и причины не создаются, заполнено поле `meetingTopicName`.
- Мероприятия привязаны напрямую к `managerToolId` и имеют `nonConformanceId: null`.

## 5. Словарь статусов и перечислений

- **Статусы проверок и чек-листов:** `InProgress` («В работе»), `Completed` («Завершён» / «Завершён»), `Draft` («Черновик»), `Archived` («В архиве»).
- **Направление (`qualityOrSafety`):** `OTPBOOC` («ОТ, ПБ и ООС»), `Quality` («Качество»), `None` / `null` (не задано).
- **Тип локации (`locationType`):** `Field` («Месторождение»), `Settlement` («Населённый пункт»).
- **Статусы несоответствий:** `Open` («Открыто»), `Closed` («Закрыто»), `Archived` («В архиве»).
- **Повторяемость (`repeatability`):** `Single` («Единичное»), `Repeating` («Повторяющееся»), `Systematic` («Системное»).
- **Статусы планов действий:** `InProgress` («В работе»), `PendingApproval` («На подтверждении»), `Closed` («Закрыто»), `Rejected` («Отклонено»).
