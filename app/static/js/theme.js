/* Tema: zgjidhet para se të shfaqet faqja dhe ruhet me një çelës të vetëm. */
(() => {
  const key = 'fletorja-theme';
  const root = document.documentElement;

  window.saveTheme = (theme) => {
    try {
      localStorage.setItem(key, theme);
    } catch (error) {
      // Tema ndryshon edhe kur shfletuesi nuk lejon ruajtjen.
    }
  };

  let theme = root.dataset.accountTheme;
  if (theme) {
    window.saveTheme(theme);
  } else {
    try {
      theme = localStorage.getItem(key);
    } catch (error) {
      theme = null;
    }
    if (theme !== 'light' && theme !== 'dark') {
      // Pa zgjedhje të ruajtur: natë nga 19:00 deri në 06:00.
      const hour = new Date().getHours();
      theme = hour >= 19 || hour < 6 ? 'dark' : 'light';
    }
  }
  root.dataset.theme = theme;
})();
