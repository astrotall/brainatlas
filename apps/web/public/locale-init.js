(function () {
  var ENGLISH_PREFIX = '/en';
  var LOCALIZED_ROUTES = ['/', '/workbook', '/kira', '/library', '/licenses', '/licenses/freesurfer', '/licenses/atlas-data', '/privacy', '/psychologist'];
  var CIS_LANGUAGES = ['ru', 'uk', 'be', 'kk', 'uz', 'ky', 'tg', 'tk', 'hy', 'az', 'ka', 'ro-md'];
  var CIS_TIME_ZONES = [
    'Europe/Moscow', 'Europe/Kaliningrad', 'Europe/Samara', 'Europe/Volgograd', 'Europe/Saratov',
    'Europe/Ulyanovsk', 'Europe/Astrakhan', 'Europe/Kirov', 'Europe/Simferopol', 'Europe/Minsk',
    'Europe/Kiev', 'Europe/Kyiv', 'Europe/Chisinau', 'Asia/Yekaterinburg', 'Asia/Omsk',
    'Asia/Novosibirsk', 'Asia/Barnaul', 'Asia/Tomsk', 'Asia/Novokuznetsk', 'Asia/Krasnoyarsk',
    'Asia/Irkutsk', 'Asia/Chita', 'Asia/Yakutsk', 'Asia/Khandyga', 'Asia/Vladivostok',
    'Asia/Ust-Nera', 'Asia/Magadan', 'Asia/Sakhalin', 'Asia/Srednekolymsk', 'Asia/Kamchatka',
    'Asia/Anadyr', 'Asia/Almaty', 'Asia/Qostanay', 'Asia/Aqtobe', 'Asia/Aqtau', 'Asia/Atyrau',
    'Asia/Oral', 'Asia/Qyzylorda', 'Asia/Tashkent', 'Asia/Samarkand', 'Asia/Bishkek',
    'Asia/Dushanbe', 'Asia/Ashgabat', 'Asia/Yerevan', 'Asia/Baku', 'Asia/Tbilisi'
  ];
  var BOT = /bot|crawl|spider|slurp|preview|lighthouse|headless/i;

  function speaksCisLanguage(languages) {
    for (var i = 0; i < languages.length; i += 1) {
      var language = String(languages[i]).toLowerCase();
      for (var j = 0; j < CIS_LANGUAGES.length; j += 1) {
        var code = CIS_LANGUAGES[j];
        if (language === code || (code.indexOf('-') === -1 && language.indexOf(code + '-') === 0)) {
          return true;
        }
      }
    }
    return false;
  }

  function remember(locale) {
    try {
      window.localStorage.setItem('conn_lang', locale);
    } catch (error) {
      return;
    }
  }

  function livesInCis() {
    try {
      return CIS_TIME_ZONES.indexOf(Intl.DateTimeFormat().resolvedOptions().timeZone) !== -1;
    } catch (error) {
      return false;
    }
  }

  try {
    var path = window.location.pathname;
    if (path.length > 1 && path.charAt(path.length - 1) === '/') {
      path = path.slice(0, -1);
    }
    if (path === ENGLISH_PREFIX || path.indexOf(ENGLISH_PREFIX + '/') === 0) {
      remember('en');
      return;
    }
    if (LOCALIZED_ROUTES.indexOf(path) === -1 || BOT.test(window.navigator.userAgent)) {
      return;
    }
    var saved = window.localStorage.getItem('conn_lang');
    var languages = window.navigator.languages || [window.navigator.language];
    var fromCis = speaksCisLanguage(languages) || livesInCis();
    if (saved === 'en' || (saved !== 'ru' && !fromCis)) {
      window.location.replace(
        ENGLISH_PREFIX + (path === '/' ? '' : path) + window.location.search + window.location.hash
      );
    } else {
      remember('ru');
    }
  } catch (error) {
    return;
  }
})();
