(function () {
  try {
    if (window.localStorage.getItem('neuroctivity-theme') === 'dark') {
      document.documentElement.classList.add('dark');
    }
  } catch (error) {
    return;
  }
})();
