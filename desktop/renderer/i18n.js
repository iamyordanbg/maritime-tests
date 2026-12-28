'use strict';
/* Texts of the program in Bulgarian and English. The language follows Windows (bg* -> Bulgarian, else English) until the user picks one. */
(function () {
  var TEXT = {
    bg: {
      appName: 'MARADTEST',
      continueAs: 'Продължи като {name}',
      retry: 'Опитай отново',
      continueLinked: 'Продължи със свързания акаунт',
      bootTitle: 'Подготвям тестовете ти…',
      bootCheck: 'Проверявам акаунта…',
      bootSync: 'Тестове: {done} от {total}',
      linkTag: 'Тестовете ти — с теб на всяка вахта, дори и без интернет.',
      linkTitle: 'Свържи програмата с акаунта си',
      linkSteps: 'На сайта отвори „Програма за Windows“ и натисни „Отвори в програмата“. Ако не се отвори сама, постави ключа тук.',
      codeLabel: 'Ключ',
      codePlaceholder: 'XXXXXXXXXXXXXXXXXXXX',
      linkButton: 'Свържи',
      linking: 'Свързване…',
      err_invalid_code: 'Кодът е грешен или е изтекъл. Вземи нов от сайта.',
      err_too_many_attempts: 'Твърде много опити. Опитай пак след малко.',
      err_offline: 'Няма връзка със сървъра. Провери интернет.',
      err_not_configured: 'Сървърът още не е готов за програмата.',
      err_unauthorized: 'Програмата е прекъсната от акаунта. Свържи я отново.',
      err_generic: 'Нещо се обърка. Опитай отново.',
      err_bad_signature: 'Лицензът не е валиден.',
      err_bad_licence: 'Лицензът не е валиден.',
      err_no_licence: 'Няма валиден лиценз. Свържи се с интернет.',
      err_clock: 'Часовникът на компютъра е върнат назад. Оправи датата и часа.',
      err_not_linked: 'Програмата не е свързана.',
    },
    en: {
      appName: 'MARADTEST',
      continueAs: 'Continue as {name}',
      retry: 'Try again',
      continueLinked: 'Continue with the linked account',
      bootTitle: 'Preparing your tests…',
      bootCheck: 'Checking your account…',
      bootSync: 'Tests: {done} of {total}',
      linkTag: 'Your tests, with you on every watch — even without internet.',
      linkTitle: 'Link the program to your account',
      linkSteps: 'On the website open “Windows program” and press “Open in the program”. If it does not open by itself, paste the key here.',
      codeLabel: 'Key',
      codePlaceholder: 'XXXXXXXXXXXXXXXXXXXX',
      linkButton: 'Link',
      linking: 'Linking…',
      err_invalid_code: 'The code is wrong or has expired. Get a new one on the website.',
      err_too_many_attempts: 'Too many attempts. Try again in a moment.',
      err_offline: 'Cannot reach the server. Check your internet.',
      err_not_configured: 'The server is not ready for the program yet.',
      err_unauthorized: 'The program was disconnected from the account. Link it again.',
      err_generic: 'Something went wrong. Try again.',
      err_bad_signature: 'The licence is not valid.',
      err_bad_licence: 'The licence is not valid.',
      err_no_licence: 'No valid licence. Connect to the internet.',
      err_clock: 'The computer clock was set back. Fix the date and time.',
      err_not_linked: 'The program is not linked.',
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
