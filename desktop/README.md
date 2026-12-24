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

## Автоматичен билд и ъпдейти
`ci/desktop-release.yml` се копира като `.github/workflows/desktop-release.yml` (ръчно качване). Tag `desktop-vX.Y.Z` билдва на Windows и качва `MARADTEST-Setup.exe`, `.blockmap` и `latest.yml` в публичното repo `iamyordanbg/maradtest-desktop`.
- Адрес за сваляне (`DESKTOP_DOWNLOAD_URL`): `https://github.com/iamyordanbg/maradtest-desktop/releases/latest/download/MARADTEST-Setup.exe`
- Програмата проверява за ъпдейти на `https://github.com/iamyordanbg/maradtest-desktop/releases/latest/download/`
- Подписване: добави secrets `CSC_LINK` и `CSC_KEY_PASSWORD` (за Azure Artifact Signing ще се донастрои стъпката).
