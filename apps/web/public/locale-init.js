(function () {
  var ENGLISH_PREFIX = '/en';
  var LOCALIZED_ROUTES = ['/', '/workbook', '/kira', '/library', '/licenses', '/licenses/freesurfer', '/licenses/atlas-data', '/privacy'];
  var BOT = /bot|crawl|spider|slurp|preview|lighthouse|headless/i;

  function remember(locale) {
    try {
      window.localStorage.setItem('conn_lang', locale);
    } catch (error) {
      return;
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
    if (saved === 'en') {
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
