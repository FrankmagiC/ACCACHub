const menuButton = document.querySelector('.menu-toggle');
const navigation = document.querySelector('.main-nav');
menuButton.addEventListener('click', () => {
  const isOpen = navigation.classList.toggle('open');
  menuButton.setAttribute('aria-expanded', String(isOpen));
});
navigation.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
  navigation.classList.remove('open');
  menuButton.setAttribute('aria-expanded', 'false');
}));

const chat = document.querySelector('#chat-dialog');
const chatFsBtn = document.querySelector('#chat-fullscreen');
document.querySelector('#chat-open').addEventListener('click', () => chat.showModal());
document.querySelector('#chat-close').addEventListener('click', () => {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  chat.classList.remove('fullscreen');
  chat.close();
});

function setChatFullscreen(on) {
  chat.classList.toggle('fullscreen', on);
  if (chatFsBtn) {
    chatFsBtn.setAttribute('aria-pressed', String(on));
    chatFsBtn.setAttribute('aria-label', on ? 'Exit fullscreen' : 'Enter fullscreen');
    chatFsBtn.querySelector('i').className = on ? 'fa-solid fa-compress' : 'fa-solid fa-expand';
  }
}

if (chatFsBtn) {
  chatFsBtn.addEventListener('click', () => {
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else if (chat.classList.contains('fullscreen')) {
      setChatFullscreen(false);
    } else if (chat.requestFullscreen) {
      chat.requestFullscreen().catch(() => setChatFullscreen(true));
    } else {
      setChatFullscreen(true);
    }
  });
  document.addEventListener('fullscreenchange', () => setChatFullscreen(!!document.fullscreenElement));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && chat.classList.contains('fullscreen')) setChatFullscreen(false);
  });
}
