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
      setupTitle: 'Добре дошъл в MARADTEST',
      setupIcon: 'Икона на работния плот',
      setupDone: 'Продължи',
      moveTitle: 'Да преместя ли акаунта тук?',
      moveText: 'Акаунтът ти сега е на компютър „{label}“. Ако продължиш, „{label}“ губи достъп завинаги, а тук работи веднага. Оставащи премествания в плана: {left}.',
      moveButton: 'Премести тук',
      cancel: 'Отказ',
      renewTitle: 'Нужна е проверка',
      renewText: 'Програмата не се е свързвала с интернет от дълго време. Включи интернет и натисни „Опитай отново“.',
      renewPhone: 'Няма интернет на компютъра? На телефона отвори {host}, „Програма за Windows“, въведи този код и напиши тук отговора:',
      renewLabel: 'Отговор от сайта',
      renewButton: 'Поднови',
      renewBack: 'Към резултатите ми',
      err_bad_reply: 'Отговорът не е верен. Провери го.',
      err_blocked: 'Този компютър вече няма достъп: акаунтът е преместен на друг компютър.',
      err_device_blocked: 'Този компютър е загубил достъп до акаунта. Пиши на поддръжката.',
      err_move_limit: 'Преместването в този план вече е използвано. Пиши на поддръжката, ако компютърът ти се е счупил.',
      err_update_required: 'Тази версия е стара. Свали новата от сайта.',
      err_no_machine_id: 'Компютърът не може да бъде разпознат. Пиши на поддръжката.',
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
      setupTitle: 'Welcome to MARADTEST',
      setupIcon: 'Icon on the desktop',
      setupDone: 'Continue',
      moveTitle: 'Move the account to this computer?',
      moveText: 'Your account is on the computer “{label}” now. If you continue, “{label}” loses access for good and this one works at once. Moves left in the plan: {left}.',
      moveButton: 'Move it here',
      cancel: 'Cancel',
      renewTitle: 'A check is needed',
      renewText: 'The program has not been connected to the internet for a long time. Turn the internet on and press “Try again”.',
      renewPhone: 'No internet on the computer? On your phone open {host}, “Windows program”, type this code and write the answer here:',
      renewLabel: 'Answer from the website',
      renewButton: 'Renew',
      renewBack: 'To my results',
      err_bad_reply: 'The answer is not right. Check it.',
      err_blocked: 'This computer has no access any more: the account was moved to another computer.',
      err_device_blocked: 'This computer has lost access to the account. Write to support.',
      err_move_limit: 'The move in this plan is already used. Write to support if your computer is broken.',
      err_update_required: 'This version is old. Download the new one from the website.',
      err_no_machine_id: 'The computer cannot be recognised. Write to support.',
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
