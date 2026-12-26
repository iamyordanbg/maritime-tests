'use strict';
/* Texts of the program in Bulgarian and English. The language follows Windows (bg* -> Bulgarian, else English) until the user picks one. */
(function () {
  var TEXT = {
    bg: {
      appName: 'MARADTEST', library: 'Библиотека', history: 'История', settings: 'Настройки',
      linkTitle: 'Свържи програмата с акаунта си', linkSteps: 'На сайта отвори „Програма за Windows“ и натисни „Отвори в програмата“. Ако не се отвори сама, постави ключа тук.',
      codeLabel: 'Ключ', codePlaceholder: 'XXXXXXXXXXXXXXXXXXXX', linkButton: 'Свържи', linking: 'Свързване…',
      err_invalid_code: 'Кодът е грешен или е изтекъл. Вземи нов от сайта.', err_too_many_attempts: 'Твърде много опити. Опитай пак след малко.',
      err_offline: 'Няма връзка със сървъра. Провери интернет.', err_not_configured: 'Сървърът още не е готов за програмата.',
      err_unauthorized: 'Програмата е прекъсната от акаунта. Свържи я отново.', err_generic: 'Нещо се обърка. Опитай отново.',
      err_bad_signature: 'Лицензът не е валиден.', err_bad_licence: 'Лицензът не е валиден.', err_no_licence: 'Няма валиден лиценз. Свържи се с интернет.',
      err_clock: 'Часовникът на компютъра е върнат назад. Оправи датата и часа.', err_expired: 'Достъпът до този тест е изтекъл.',
      err_no_attempts: 'Няма повече опити за този тест.', err_not_licensed: 'Този тест не е включен в плана ти.',
      err_not_downloaded: 'Тестът не е свален.', err_no_simulator: 'Този тест няма симулатор.', err_not_linked: 'Програмата не е свързана.',
      noTests: 'Няма тестове за офлайн. Избери тест в Библиотеката на сайта и натисни „Обнови“.',
      refresh: 'Обнови', refreshing: 'Обновяване…', online: 'Синхронизирано', pending: 'Чакат изпращане: {n}',
      download: 'Свали', update: 'Обнови теста', remove: 'Премахни', downloading: 'Сваляне {done}/{total}',
      downloaded: 'Свален', notDownloaded: 'Не е свален', updateAvailable: 'Има нова версия',
      modeTest: 'Тест', modeMix: 'Разбъркан', modeSimulator: 'Симулатор', questions: '{n} въпроса', attempts: 'Опити: {n}',
      validUntil: 'Валиден до {d}', access_ok: '', access_expired: 'Изтекъл', access_no_attempts: 'Няма опити', access_clock: 'Грешен часовник',
      access_not_licensed: 'Не е включен', access_no_licence: 'Няма лиценз',
      question: 'Въпрос {i} от {n}', previous: 'Назад', next: 'Напред', finish: 'Завърши', timeLeft: 'Остава: {t}',
      abort: 'Изход', abortAsk: 'Да излезеш ли без да завършиш? Отговорите няма да се запишат и опит не се губи.', abortYes: 'Изход',
      finishAsk: 'Да завършиш ли теста? Неотговорените въпроси се броят за грешни.', finishYes: 'Завърши', finishNo: 'Продължи',
      passed: 'Издържан', failed: 'Неиздържан', scoreLine: '{s} от {t} верни', backToLibrary: 'Към библиотеката',
      status_pending: 'Ще се изпрати при връзка', status_saved: 'Записан в историята ти', status_quota_exceeded: 'Не е записан: няма повече опити',
      status_no_access: 'Не е записан: планът не покрива теста', status_invalid: 'Не е записан',
      review: 'Преглед', yourAnswer: 'Твоят отговор', correctAnswer: 'Верен отговор', notAnswered: 'Без отговор',
      noHistory: 'Още няма решени тестове.', linkedComputer: 'Свързан компютър', language: 'Език', unlink: 'Прекъсни връзката',
      unlinkAsk: 'Свалените тестове ще се изтрият от този компютър. Резултатите, които чакат, остават. Да прекъсна ли?',
      version: 'Версия {v}', updateReady: 'Има нова версия на програмата.', restart: 'Рестартирай и обнови',
      clockWarn: 'Часовникът на компютъра е върнат назад. Тестовете са заключени, докато не го оправиш.',
      lastSync: 'Последна проверка на лиценза: {d}', cancel: 'Отказ', kindDeck: 'Палуба', kindEngine: 'Машина',
    },
    en: {
      appName: 'MARADTEST', library: 'Library', history: 'History', settings: 'Settings',
      linkTitle: 'Link the program to your account', linkSteps: 'On the website open “Windows program” and press “Open in the program”. If it does not open by itself, paste the key here.',
      codeLabel: 'Key', codePlaceholder: 'XXXXXXXXXXXXXXXXXXXX', linkButton: 'Link', linking: 'Linking…',
      err_invalid_code: 'The code is wrong or has expired. Get a new one on the website.', err_too_many_attempts: 'Too many attempts. Try again in a moment.',
      err_offline: 'Cannot reach the server. Check your internet.', err_not_configured: 'The server is not ready for the program yet.',
      err_unauthorized: 'The program was disconnected from the account. Link it again.', err_generic: 'Something went wrong. Try again.',
      err_bad_signature: 'The licence is not valid.', err_bad_licence: 'The licence is not valid.', err_no_licence: 'No valid licence. Connect to the internet.',
      err_clock: 'The computer clock was set back. Fix the date and time.', err_expired: 'Access to this test has ended.',
      err_no_attempts: 'No attempts left for this test.', err_not_licensed: 'This test is not included in your plan.',
      err_not_downloaded: 'The test is not downloaded.', err_no_simulator: 'This test has no simulator.', err_not_linked: 'The program is not linked.',
      noTests: 'No tests for offline use. Choose a test in the Library on the website and press “Refresh”.',
      refresh: 'Refresh', refreshing: 'Refreshing…', online: 'Synced', pending: 'Waiting to be sent: {n}',
      download: 'Download', update: 'Update test', remove: 'Remove', downloading: 'Downloading {done}/{total}',
      downloaded: 'Downloaded', notDownloaded: 'Not downloaded', updateAvailable: 'New version available',
      modeTest: 'Test', modeMix: 'Mix', modeSimulator: 'Simulator', questions: '{n} questions', attempts: 'Attempts: {n}',
      validUntil: 'Valid until {d}', access_ok: '', access_expired: 'Expired', access_no_attempts: 'No attempts', access_clock: 'Wrong clock',
      access_not_licensed: 'Not included', access_no_licence: 'No licence',
      question: 'Question {i} of {n}', previous: 'Back', next: 'Next', finish: 'Finish', timeLeft: 'Time left: {t}',
      abort: 'Exit', abortAsk: 'Leave without finishing? Your answers will not be saved and no attempt is used.', abortYes: 'Exit',
      finishAsk: 'Finish the test? Unanswered questions count as wrong.', finishYes: 'Finish', finishNo: 'Keep going',
      passed: 'Passed', failed: 'Failed', scoreLine: '{s} of {t} correct', backToLibrary: 'Back to the library',
      status_pending: 'Will be sent when online', status_saved: 'Saved in your history', status_quota_exceeded: 'Not saved: no attempts left',
      status_no_access: 'Not saved: your plan does not cover the test', status_invalid: 'Not saved',
      review: 'Review', yourAnswer: 'Your answer', correctAnswer: 'Correct answer', notAnswered: 'No answer',
      noHistory: 'No tests solved yet.', linkedComputer: 'Linked computer', language: 'Language', unlink: 'Disconnect',
      unlinkAsk: 'Downloaded tests will be deleted from this computer. Results waiting to be sent stay. Disconnect?',
      version: 'Version {v}', updateReady: 'A new version of the program is ready.', restart: 'Restart and update',
      clockWarn: 'The computer clock was set back. Tests are locked until you fix it.',
      lastSync: 'Licence last checked: {d}', cancel: 'Cancel', kindDeck: 'Deck', kindEngine: 'Engine',
    },
  };

  var lang = 'en';

  function setLang(value) { lang = value === 'bg' ? 'bg' : 'en'; document.documentElement.lang = lang; }
  function fromLocale(locale) { return String(locale || '').toLowerCase().indexOf('bg') === 0 ? 'bg' : 'en'; }

  /** t('key', {n: 3}) -> text with {n} filled. A key without a text is a bug: it is shown as the key, never hidden. */
  function t(key, vars) {
    var text = TEXT[lang][key];
    if (text === undefined) { text = key; }
    return text.replace(/\{(\w+)\}/g, function (_m, name) { return vars && vars[name] !== undefined ? String(vars[name]) : ''; });
  }

  window.I18N = { t: t, setLang: setLang, fromLocale: fromLocale, TEXT: TEXT, current: function () { return lang; } };
}());
