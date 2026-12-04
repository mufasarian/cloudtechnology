# cloudtechnology

Telegram-бот отвечает на `/start` и `/help`. GitHub Actions собирает Docker-образ, отправляет его в Yandex Container Registry и развёртывает в Yandex Serverless Containers.

## Локальный запуск

```sh
docker build -t cloudtechnology-bot .
docker run --rm -p 127.0.0.1:8080:8080 -e TELEGRAM_WEBHOOK_SECRET=local-test cloudtechnology-bot
```

В другом терминале проверьте обработчик:

```sh
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/webhook \
  -H 'Content-Type: application/json' \
  -H 'X-Telegram-Bot-Api-Secret-Token: local-test' \
  -d '{"message":{"chat":{"id":123},"text":"/start"}}'
```

## Подключение GitHub Actions к Yandex Cloud

1. В каталоге Yandex Cloud создайте Container Registry и две сервисные учётные записи.
   - Для учётной записи GitHub Actions назначьте `container-registry.images.pusher` на реестр, `serverless.containers.admin` на каталог и `iam.serviceAccounts.user` на учётную запись контейнера.
   - Для учётной записи контейнера назначьте `container-registry.images.puller` на реестр и `lockbox.payloadViewer` на секрет из следующего шага.
2. В Yandex Lockbox создайте секрет с ключом `webhook_secret`. Для значения сгенерируйте случайную строку командой `openssl rand -hex 32` и сохраните её в Lockbox. Запишите идентификаторы секрета и его версии.
3. Настройте [федерацию GitHub Actions в Yandex Cloud](https://yandex.cloud/ru/docs/iam/tutorials/wlif-github-integration) для учётной записи GitHub Actions. Ограничьте привязку субъектом `repo:mufasarian/cloudtechnology:ref:refs/heads/main`.
4. В [переменных GitHub Actions](https://github.com/mufasarian/cloudtechnology/settings/variables/actions) добавьте идентификаторы ресурсов:

   | Переменная | Значение |
   | --- | --- |
   | `YC_FOLDER_ID` | Каталог Yandex Cloud |
   | `YC_REGISTRY_ID` | Container Registry |
   | `YC_DEPLOY_SA_ID` | Сервисная учётная запись GitHub Actions |
   | `YC_RUNTIME_SA_ID` | Сервисная учётная запись контейнера |
   | `YC_LOCKBOX_SECRET_ID` | Секрет Lockbox |
   | `YC_LOCKBOX_VERSION_ID` | Версия секрета Lockbox |

5. Когда файлы окажутся в `main`, откройте [GitHub Actions](https://github.com/mufasarian/cloudtechnology/actions), выберите **Deploy Telegram bot to Yandex Cloud** и запустите **Run workflow** на `main`. После запуска workflow проверяет `/health` новой ревизии. Возьмите URL вызова контейнера в консоли Yandex Cloud.
6. Создайте бота командой `/newbot` в [@BotFather](https://t.me/BotFather). Из локального терминала зарегистрируйте webhook:

   ```sh
   python3 register_webhook.py 'https://<container-id>.containers.yandexcloud.net'
   ```

   В скрытые поля введите токен BotFather и значение `webhook_secret` из Lockbox. Затем отправьте боту `/start` в Telegram. При перевыпуске этого секрета обновите `YC_LOCKBOX_VERSION_ID`, запустите workflow и повторно зарегистрируйте webhook с новым значением.
