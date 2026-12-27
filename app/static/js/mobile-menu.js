// Hamburger menu of the landing page and the free demo (css/mobile-menu.css, templates/_landing_menu.html).
function toggleMobileMenu(){
  var menu = document.getElementById('mobileMenu');
  var btn = document.getElementById('hamburgerBtn');
  var isOpen = menu.classList.toggle('open');
  btn.classList.toggle('open', isOpen);
  document.body.style.overflow = isOpen ? 'hidden' : '';
}
function closeMobileMenu(){
  document.getElementById('mobileMenu').classList.remove('open');
  document.getElementById('hamburgerBtn').classList.remove('open');
  document.body.style.overflow = '';
}
