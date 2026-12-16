# Развёртывание на GitHub и WordPress (`life.burservis.ru`)

Пошаговая инструкция по запуску проекта на репозитории `https://github.com/cerikopik-v2/audit-report` и корпоративном портале WordPress.

---

## Шаг 1. Загрузка кода в GitHub

Выполните в корне проекта (`f:\Antigravity\Audit-report`):

```powershell
git init -b main
git status
```

> **Обязательно проверьте вывод `git status`:** файлов `.env`, `.venv/`, `output/` и `wordpress/*.zip` **не должно быть** в списке на коммит (они закрыты через `.gitignore`).

Если всё чисто, сделайте первый коммит и отправьте в репозиторий:

```powershell
git add .
git commit -m "Initial Audit-report generator, GitHub Actions workflow, and WP plugin"
git remote add origin https://github.com/cerikopik-v2/audit-report.git
git push -u origin main
```

---

## Шаг 2. Настройка секретов в GitHub (Secrets)

Откройте на GitHub: **`cerikopik-v2/audit-report` → Settings → Secrets and variables → Actions → New repository secret**.

Добавьте следующие секреты (**Repository secrets**):

| Секрет | Обязательно | Значение / пример |
|---|---|---|
| `BRIZ_BASE_URL` | Нет (по умолч. `https://briz.burworld.ru`) | `https://briz.burworld.ru` |
| `BRIZ_USERNAME` | **Да** | Логин учётной записи для входа в БРИЗ (Keycloak) |
| `BRIZ_PASSWORD` | **Да** | Пароль учётной записи БРИЗ |
| `SMTP_HOST` | **Да** | Адрес корпоративного SMTP-сервера (напр. `mail.burservis.ru`) |
| `SMTP_PORT` | Нет (по умолч. `587`) | `587` (авто-STARTTLS) или `465` (SSL) |
| `SMTP_USERNAME` | **Да** (если сервер требует авторизацию) | Логин SMTP-ящика для рассылки (напр. `life@burservis.ru`) |
| `SMTP_PASSWORD` | **Да** (если сервер требует авторизацию) | Пароль от SMTP-ящика |
| `SMTP_FROM_ADDRESS` | **Да** | Адрес отправителя в заголовке письма (напр. `life@burservis.ru`) |

> Шифрование (SSL на порту `465` или STARTTLS на `587`/`25`) определяется автоматически, дополнительные переменные `SMTP_USE_TLS` / `SMTP_USE_SSL` не требуются. В GitHub Actions переменная `BRIZ_SSL_VERIFY` принудительно выставлена в `"true"`, так как раннер GitHub обращается к `briz.burworld.ru` напрямую без локального ESET SSL Filter.

---

## Шаг 3. Проверка работы в GitHub Actions (без WordPress)

1. Перейдите в репозиторий → вкладка **Actions** → выберите **Generate БРИЗ PDF Report**.
2. Нажмите **Run workflow**:
   - `entity_type`: `audits`
   - `record_number`: `3934`
   - `recipient_email`: ваш корпоративный email
   - `requester_name`: ваше ФИО
3. Дождитесь завершения (~1 минута) и проверьте, что PDF пришёл на почту.
4. *(Рекомендуется)* Также проверьте несуществующий номер (например `999999`) — на почту должно прийти уведомление о том, что запись не найдена.

---

## Шаг 4. Выпуск токена GitHub для WordPress

Чтобы портал `life.burservis.ru` мог запускать workflow:

1. В правом верхнем углу GitHub откройте **Settings (профиля) → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Заполните:
   - **Token name:** `life-burservis-audit-report`
   - **Expiration:** выберите нужный срок (не забудьте обновлять токен до истечения)
   - **Repository access:** **Only select repositories** → выберите `cerikopik-v2/audit-report`
   - **Permissions → Repository permissions → Actions:** **Read and write** (остальные права не требуются).
3. Нажмите **Generate token** и скопируйте токен (`github_pat_...`).

---

## Шаг 5. Установка и настройка плагина на `life.burservis.ru`

> **Важно (если ранее уже загружалась сборка v1.0.0):** перед повторной установкой удалите на сервере (по SFTP / в файловом менеджере в `wp-content/plugins/`) возможные остатки старой неудачной распаковки — папку `briz-audit-report` или файлы с обратным слэшем в имени вида `briz-audit-report\...` (возникали при сборке архива через Windows `Compress-Archive`).
> Для пересборки архива на Windows всегда используйте `python scripts/build_wp_plugin_zip.py` (НЕ `Compress-Archive`), чтобы в ZIP были строго POSIX-пути `/`.

1. В админ-панели WordPress перейдите в **Плагины → Добавить новый → Загрузить плагин**.
2. Выберите готовый архив [`wordpress/briz-audit-report.zip`](wordpress/briz-audit-report.zip), нажмите **Установить** и **Активировать**.
3. Откройте **Настройки → Отчёты БРИЗ**:
   - **Репозиторий GitHub:** `cerikopik-v2/audit-report`
   - **Ветка:** `main`
   - **Файл workflow:** `generate-report.yml`
   - **GitHub Token:** вставьте токен из Шага 4 *(либо при наличии доступа к файлам можно прописать `define('BRIZ_GITHUB_TOKEN', 'github_pat_...');` в `wp-config.php` — тогда токен в базе WP не хранится)*.
   - **Разрешённые домены email** *(рекомендуется)*: например `burservis.ru, burworld.ru`.
4. Нажмите **Сохранить настройки**, затем нажмите **«Проверить подключение к GitHub»** — должно появиться зелёное сообщение: *«Подключение успешно! Workflow „Generate БРИЗ PDF Report“ найден (статус: active)»*.
5. Создайте или отредактируйте нужную страницу на `life.burservis.ru` (доступную авторизованным сотрудникам) и вставьте шорткод:

   ```text
   [briz_audit_report]
   ```

6. Откройте страницу под своим пользователем, выберите раздел, введите номер `3934` и нажмите **«Сформировать и отправить PDF»**.
