# Maradtest за Windows

Прозорецът показва самия сайт. Без интернет същите страници се рисуват от шаблоните на сайта и изтеглените тестове (само платени планове).

- `renderer/` - екранът с фара (свързване и подготовка); единственият собствен екран
- `src/main/gateway.js` - всяка заявка на прозореца: към сайта, а без връзка - към `src/site/offline.js`
- `src/site/` - сайтът без интернет: `templates.js` (Jinja в nunjucks), `pages.js` (данните на страниците), `mirror.js` (копие на шаблоните и CSS/JS)
- `src/core/` - връзка, лиценз, шифровано хранилище, оценяване, изпращане на резултати

## Разработка
    npm install
    npm start                 # сървър: app.config.json или MARADTEST_SERVER_URL
    npm test                  # unit, end-to-end срещу Flask и сравнение на страниците със сайта (нужни са python и зависимостите на сайта)
    NODE_PATH=$(npm root -g) node test/app.e2e.js     # истинската програма до сайта в браузър (нужен е playwright)

## Билд
    npm run dist -- -c.publish.provider=generic -c.publish.url=https://<адрес-за-ъпдейти>
Подписване: сертификат за code signing през env `CSC_LINK` / `CSC_KEY_PASSWORD` (без него Windows показва предупреждение). Иконата се слага в `build/icon.ico`.

## Сигурност
- прозорец: contextIsolation, sandbox, без достъп до Node; мостът към програмата е само за екрана с фара, страниците на сайта го нямат. Чужди адреси се отварят в браузъра.
- данни: AES-256-GCM, ключът е защитен от Windows (safeStorage), няма резервен вариант без защита.
- лиценз: Ed25519, публичният ключ се закрепва при връзката.

## Автоматичен билд и ъпдейти
`ci/desktop-release.yml` се копира като `.github/workflows/desktop-release.yml` (ръчно качване). Tag `desktop-vX.Y.Z` билдва на Windows и качва `MARADTEST-Setup.exe`, `.blockmap` и `latest.yml` в публичното repo `iamyordanbg/maradtest-desktop`.
- Адрес за сваляне (`DESKTOP_DOWNLOAD_URL`): `https://github.com/iamyordanbg/maradtest-desktop/releases/latest/download/MARADTEST-Setup.exe`
- Програмата проверява за ъпдейти на `https://github.com/iamyordanbg/maradtest-desktop/releases/latest/download/`
- Подписване: добави secrets `CSC_LINK` и `CSC_KEY_PASSWORD` (за Azure Artifact Signing ще се донастрои стъпката).
