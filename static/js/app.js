// Small, dependency-free interactions for mobile navigation and notices.
document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.querySelector('.nav-links');
  if (toggle && nav) toggle.addEventListener('click', () => {
    const open = nav.classList.toggle('open');
    toggle.setAttribute('aria-expanded', String(open));
  });

  document.querySelectorAll('.flash button').forEach(button => {
    button.addEventListener('click', () => button.closest('.flash').remove());
  });

  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', event => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  // Keep menu cards tidy if a remote food photo cannot be reached.
  document.querySelectorAll('.food-image img').forEach(image => {
    image.addEventListener('error', () => image.closest('.food-image').classList.add('image-error'));
  });
});
