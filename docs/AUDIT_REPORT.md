# Технический аудит расширения Article Writer (imperal-article-writer-extension)

**Дата проведения:** 2026-11-27  
**Версия расширения в коде:** 2.6.0 (`article-writer-extension/app.py:45`, `article-writer-extension/imperal.json:5`)  
**Версия в pyproject.toml:** 2.5.0 (`article-writer-extension/pyproject.toml:3`)  
**Окружение тестирования:** Python 3.12.12, pytest 9.1.1, imperal-sdk 5.9.12 и imperal-sdk 6.12.0  

---

## 1. Сводка результатов аудита

- **Совместимость с SDK 6.12.0:** Высокая. Основные механизмы (`Extension`, `ChatExtension`, `@chat.function`, `@ext.panel`, `@ext.skeleton`, `@ext.tool`, `@ext.file_sink`, `@ext.cache_model`, `@ext.secret`, `@ext.health_check`, `ActionResult`, `ui.*`, `MockContext`) полностью работоспособны и не имеют ломающих изменений при переходе с 5.9.12 на 6.12.0. Все 75 unit-тестов успешно проходят (exit 0).
- **Инструментарий Вебби (Chat Tools):** Архитектура чат-инструментов выстроена чисто: строгое разделение между лёгкими метаданными (`ArticleSummary` в `response_models.py:60`) и полным телом статьи (`ArticleTextRecord`, `ArticleFullText`). Входные параметры защищены валидатором плейсхолдеров (`params.py:23-39`), что исключает галлюцинации LLM.
- **Главные выявленные проблемы и расхождения:**
  1. Рассинхронизация версий в метаданных (`pyproject.toml:3` указывает `2.5.0`, а `app.py:45` и `imperal.json:5` — `2.6.0`).
  2. В `pyproject.toml:6` зафиксирована зависимость `imperal-sdk>=5.9.11`, а в манифесте `imperal.json:3` прописан `sdk_version: 5.9.12`. Свежий SDK на PyPI — `6.12.0`.
  3. Устаревшее описание в манифесте `imperal.json:7` ("AI-powered WordPress content studio...") не соответствует текущему каноническому описанию в `app.py:47-51`.
  4. Рассинхрон состава инструментов: на живой платформе в арсенале расширения зарегистрированы инструменты публикации в блоги/CMS (`configure_blog_target`, `delete_blog_target`, `get_blog_categories`, `list_blog_targets`, `test_blog_target_connection`), однако в локальном кодовом репозитории `article-writer-extension` соответствующий код отсутствует (он не закомичен или вынесен в отдельный бэкенд/модуль).

---

## 2. Помодульный анализ и ссылки на код

### 2.1. Инициализация и конфигурация (`app.py`, `pyproject.toml`, `imperal.json`)
- `article-writer-extension/pyproject.toml:3` — версия `2.5.0`. Требуется поднять до `2.6.0` в соответствии с кодом.
- `article-writer-extension/pyproject.toml:6` — `dependencies = ["imperal-sdk>=5.9.11"]`. Рекомендуется обновить до `>=6.12.0` после завершения миграции.
- `article-writer-extension/app.py:41` — `SERVER_URL = os.environ.get("ARTICLE_WRITER_BACKEND_URL", "") or "https://api.webhostmost.com/article-writer"`. Каноническое имя WEBHOSTMOST соблюдено.
- `article-writer-extension/app.py:43-62` — корректная инициализация `ext = Extension("imperal-article-writer-extension", ...)`.
- `article-writer-extension/app.py:64-84` — `ChatExtension(ext, tool_name="article_writer", max_rounds=10)`. Системный промпт содержит чёткие директивы для Вебби по сбору фактов (`source_snippets`), ссылок (`reference_links`) и работе с редактированием.
- `article-writer-extension/app.py:91-97` — `@ext.file_sink("generate_article", accepts=["application/pdf", "text/*", "doc"], arg="brief", arg_kind="text")` — механизм File Mage L3 подключен корректно.
- `article-writer-extension/app.py:99-109` — секрет `backend_jwt` зарегистрирован со `scope="app"` и переменной окружения `IMPERAL_APPSECRET_ARTICLE_WRITER_BACKEND_JWT`.
- `article-writer-extension/app.py:119-120` — модель кэша зарегистрирована через `@ext.cache_model("article_writer_backend_payload")(CachedBackendPayload)`.

### 2.2. Клиент API (`api_client.py`)
- `article-writer-extension/api_client.py:49-56` — функция `_err` формирует структурированный `ActionResult.error` с кодами ошибок (`error_code`, `retryable`), что удовлетворяет требованиям платформы по предотвращению `EXT_UNSTRUCTURED_ERROR`.
- `article-writer-extension/api_client.py:70-80` — проверяется наличие `backend_jwt` и передаётся заголовок `X-Imperal-Id: ctx.user.imperal_id`. В случае отсутствия токена выставляется флаг `_config: True`.

### 2.3. Инструменты проектов (`handlers_projects.py`)
- `article-writer-extension/handlers_projects.py:48-70` — `create_project`. Возвращает `ProjectRecord`, обновляет `sidebar`.
- `article-writer-extension/handlers_projects.py:72-103` — `list_projects`. `action_type="read"`, `chain_callable=True`, возвращает `ProjectListResponse` и строится UI `DataTable` / `Empty`.
- `article-writer-extension/handlers_projects.py:105-131` — `update_project_context`. Валидирует передачу хотя бы одного поля.
- `article-writer-extension/handlers_projects.py:133-152` — `delete_project`. Каскадное удаление с `action_type="destructive"`.
- `article-writer-extension/handlers_projects.py:154-182` — `open_project`. Инструмент переключения навигации: сохраняет nav state (`save_nav`) и сбрасывает `article_id`, вызывая одновременный рефреш `sidebar` и `workspace`.
- `article-writer-extension/handlers_projects.py:190-281` — инструменты внутренних ссылок: `add_reference_link`, `list_reference_links`, `remove_reference_link`. Полная поддержка дедупликации по URL и анкорных описаний.

### 2.4. Инструменты статей (`handlers_articles.py`)
- `article-writer-extension/handlers_articles.py:52-74` — `create_article`. Создаёт каркас статьи (`status="idea"`).
- `article-writer-extension/handlers_articles.py:76-115` — `list_articles`. Гарантированно возвращает метаданные без тела статьи (экономия токенов контекста). Поддерживает фильтрацию по `project_id` и `status`.
- `article-writer-extension/handlers_articles.py:117-137` — `update_article_status`.
- `article-writer-extension/handlers_articles.py:139-168` — `update_article_meta`. Частичное обновление заголовка, мета-описания и таргетированного ключевика.
- `article-writer-extension/handlers_articles.py:170-204` — `save_article_section`. Ручная правка секции без генерации.
- `article-writer-extension/handlers_articles.py:206-242` — `save_full_article`. Панельный инструмент сохранения объединённого HTML TipTap редактора.
- `article-writer-extension/handlers_articles.py:244-260` — `delete_article`.
- `article-writer-extension/handlers_articles.py:262-287` — `export_article_text`. Контролируемый экспорт полного текста (`html` и `text`) для внешних расширений (Mail, Notes).

### 2.5. Генерация и правка статей (`handlers_generate.py`)
- `article-writer-extension/handlers_generate.py:20-55` — `generate_article`. Запускает асинхронный пайплайн бэкенда, возвращает `GenerationJobResponse(job_id, status="queued")`. Документирован паттерн опроса через `list_articles(status='review')`.
- `article-writer-extension/handlers_generate.py:57-95` — `patch_article`. Точечный рерайт секции по естественной инструкции. Возвращает превью и флаг `matched`.

### 2.6. Полное чтение и редактирование Вебби (`handlers_edit.py`)
- `article-writer-extension/handlers_edit.py:24-47` — `read_full_article`. Возвращает полный Markdown (`# Title`, `## Sections`, тело).
- `article-writer-extension/handlers_edit.py:49-84` — `edit_full_article`. Детерминированно парсит Markdown через `markdown_to_document` и обновляет секции и заголовок через бэкенд без повторного вызова LLM.

### 2.7. Скелетон и проактивные уведомления (`skeleton.py`)
- `article-writer-extension/skeleton.py:57-129` — `skeleton_refresh_overview`. Сохраняет счетчик `review` статей в `ctx.store` (`article_writer_notify_state`) и инициирует проактивное уведомление через `ctx.notify()`, когда генерация завершена.
- `article-writer-extension/skeleton.py:131-153` — резервный `skeleton_alert_article_writer_overview`.

### 2.8. Панели интерфейса (`panels_side.py`, `panels_workspace.py`)
- `article-writer-extension/panels_side.py:53-109` — левая панель со списком проектов и формой создания проекта.
- `article-writer-extension/panels_workspace.py:176-191` — центральная панель с канбан-доской статей по статусам и визуальным редактором `RichEditor`.

---

## 3. Рекомендации к устранению

1. Обновить версию в `pyproject.toml:3` с `2.5.0` до `2.6.0`.
2. Обновить `dependencies` в `pyproject.toml:6` до `imperal-sdk>=6.12.0`.
3. В `imperal.json:3` актуализировать `sdk_version` до `6.12.0` и перегенерировать схему параметров через канонический CLI `imperal manifest`.
4. В `imperal.json:7` заменить устаревшее описание на актуальное из `app.py:47-51`.
5. Решить вопрос с инструментами блог-таргетов: если они должны поддерживаться этим расширением, перенести их код в репозиторий.
