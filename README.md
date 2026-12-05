# Учебный портал «Облачные технологии»

Сайт курса публикуется в GitHub Pages. Ссылки на сайте ведут в Nextcloud и в Telegram-группу курса. На виртуальной машине Yandex Cloud Docker Compose запускает Nextcloud, PostgreSQL и Caddy. Контейнер бота раз в минуту проверяет папки Nextcloud по WebDAV и отправляет уведомления в Telegram.

## Запуск только в Docker

Нужен Docker с Compose 2.24.4 или новее. Yandex Cloud, домен и GitHub Pages для локального запуска не нужны.

```bash
git clone https://github.com/mufasarian/cloudtechnology.git
cd cloudtechnology
test -e .env || install -m 600 .env.example .env
```

В `.env` укажите `CLOUD_DOMAIN=localhost` и случайный `POSTGRES_PASSWORD` (например, из `openssl rand -hex 32`). Для автоматической установки можно также задать `NEXTCLOUD_ADMIN_USER` и `NEXTCLOUD_ADMIN_PASSWORD`. Если оставить оба поля пустыми, Nextcloud предложит создать администратора в браузере.

```bash
docker compose -f compose.yaml -f compose.local.yaml up -d
```

Откройте [сайт курса](http://localhost:8080/portal/) на компьютере, где работает Docker. Кнопка Nextcloud на сайте открывает файлы курса. При первом запуске дождитесь установки и завершите настройку, если Nextcloud её запросит. Доступ к сайту и Nextcloud ограничен этим компьютером.

Для уведомлений создайте в Nextcloud папку `Облачные технологии` с подпапками `Лекции`, `Задания` и `Отчёты`. Выполните шаги из раздела «Telegram-уведомления», используя локальную команду запуска:

```bash
docker compose -f compose.yaml -f compose.local.yaml --profile notifications up -d --build
```

Бот обращается к Nextcloud внутри сети Docker. Telegram по-прежнему требует токен BotFather, ID группы и интернет. Ссылки Nextcloud в локальных уведомлениях открываются только на компьютере с Docker. Ссылку на Telegram-группу можно добавить в `site/config.js`.

## Роли и тест в Telegram

После установки Nextcloud войдите под администратором, которого создали в браузере или задали в `.env`. В терминале выполните:

```bash
bash scripts/create-course-users.sh
```

Команда создаёт преподавателя `teacher` и учеников `student01`, `student02`. Пароли новых пользователей сохраняются в локальном `.env.accounts`. В Nextcloud администратор управляет учётными записями. Преподаватель создаёт папки курса и даёт группе `students` доступ к материалам.

Для теста задайте в локальном `.env` свежий `TELEGRAM_BOT_TOKEN` от BotFather и запустите контейнер:

```bash
docker compose -f compose.yaml -f compose.local.yaml --profile notifications up -d --build bot
```

В личном чате с ботом откройте `/test`, выберите ответы на три вопроса и проверьте оценку через `/result`. Если в `.env` указан ID личного чата преподавателя в `TELEGRAM_TEACHER_CHAT_ID`, преподаватель видит последние 10 работ по команде `/results`. Бот использует Telegram ID для результатов. Учётные записи Nextcloud и Telegram здесь отдельные.

Тест работает без `TELEGRAM_GROUP_CHAT_ID`. ID группы и пароль приложения Nextcloud нужны для уведомлений. Для опроса Telegram должен быть доступен из Docker. Если на этом боте ранее был настроен webhook, отключите его перед запуском контейнера.

[ER-диаграмма базы тестов](docs/quiz-er.md)

## Публичный вариант

Следующие шаги нужны при размещении проекта на виртуальной машине с публичным доменом.

## 1. Nextcloud на Yandex Cloud

1. Создайте ВМ в Yandex Compute Cloud с Ubuntu, Docker Engine и плагином Docker Compose. Назначьте публичный IP и направьте на него DNS-запись своего домена, например `cloud.your-domain.ru`. Откройте входящие TCP-порты 80 и 443 для Caddy и настройте доступ по SSH.
2. На ВМ клонируйте репозиторий и подготовьте конфигурацию:

   ```bash
   git clone https://github.com/mufasarian/cloudtechnology.git
   cd cloudtechnology
   test -e .env || install -m 600 .env.example .env
   ```

   В `.env` заполните `CLOUD_DOMAIN` (только имя домена) и `POSTGRES_PASSWORD` (случайное значение, например из `openssl rand -hex 32`).
3. Выполните `docker compose up -d`. Откройте `https://ПУБЛИЧНЫЙ-ДОМЕН` и завершите настройку Nextcloud. Создайте учётную запись преподавателя и в ней папку `Облачные технологии` с подпапками `Лекции`, `Задания` и `Отчёты`. Поделитесь лекциями и заданиями с группой учащихся на чтение. Для отчётов создайте ссылку «Только загрузка», чтобы учащиеся не видели чужие файлы.
4. Проверьте, что `/status.php` на публичном адресе Nextcloud возвращает `"installed": true`.

## 2. Telegram-уведомления

1. Создайте бота через [@BotFather](https://t.me/BotFather), добавьте его в группу курса и разрешите отправку сообщений. Если вы уже регистрировали webhook именно для этого бота, отключите его перед получением идентификатора чата через Telegram Bot API `getUpdates`.
2. В Nextcloud откройте настройки безопасности учётной записи преподавателя и создайте пароль приложения.
3. Заполните в файле `.env` на ВМ логин преподавателя (`NEXTCLOUD_USER`), пароль приложения (`NEXTCLOUD_APP_PASSWORD`), токен бота (`TELEGRAM_BOT_TOKEN`) и ID Telegram-группы (`TELEGRAM_GROUP_CHAT_ID`). ID чата можно получить из `message.chat.id` в ответе Bot API `getUpdates` после того, как кто-нибудь отправит в группе команду, адресованную боту. Для сообщений о сданных отчётах укажите личный чат преподавателя в `TELEGRAM_TEACHER_CHAT_ID`. Преподаватель должен сначала открыть чат с ботом и нажать **Start**.
4. Выполните `docker compose --profile notifications up -d --build`. Дождитесь первого сканирования, затем загрузите новый файл в папку «Лекции» и проверьте группу. Старые файлы при первом сканировании сохраняются как исходное состояние. Бот проверяет файлы на верхнем уровне каждой из трёх папок.
5. Чтобы включить напоминания за сутки, заполните `deadlines.json` на ВМ объектами вида `{"title":"Лабораторная работа","due":"2026-12-20T18:00:00+05:00"}` и пересоберите контейнер командой `docker compose --profile notifications up -d --build bot`. Состояние уведомлений хранится в томе `bot-state`.

## 3. GitHub Pages

1. Укажите HTTPS-адрес Nextcloud и ссылку на Telegram-группу в `site/config.js`. Добавляйте ссылку-приглашение только если она предназначена для публичного размещения.
2. В [Settings → Pages](https://github.com/mufasarian/cloudtechnology/settings/pages) выберите **Source → GitHub Actions**. После этого отправьте изменение в `main` или запустите **Publish course website** в [Actions](https://github.com/mufasarian/cloudtechnology/actions).
3. Откройте опубликованный портал по адресу из GitHub Actions. Проверьте, что ссылки ведут в ваше облако и в группу курса.

Токен Telegram, пароль БД и пароль приложения Nextcloud хранятся в `.env` на ВМ. На GitHub Pages публикуется только папка `site`.
