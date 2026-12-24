# Maradtest за Windows

Програма с вграден интерфейс за решаване на тестове офлайн (само платени планове).

## Разработка
    npm install
    npm start                 # сървър: app.config.json или MARADTEST_SERVER_URL
    npm test                  # unit + истински end-to-end срещу Flask (нужни са python и зависимостите на сайта)

## Билд
    npm run dist -- -c.publish.provider=generic -c.publish.url=https://<адрес-за-ъпдейти>
Подписване: сертификат за code signing през env `CSC_LINK` / `CSC_KEY_PASSWORD` (без него Windows показва предупреждение). Иконата се слага в `build/icon.ico`.

## Сигурност
- renderer: contextIsolation, sandbox, строг CSP, без inline код, без достъп до Node.
- данни: AES-256-GCM, ключът е защитен от Windows (safeStorage), няма резервен вариант без защита.
- лиценз: Ed25519, публичният ключ се закрепва при връзката.
