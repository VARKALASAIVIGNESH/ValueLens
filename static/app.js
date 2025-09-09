// Smooth scroll to chart on generate
(function(){
  const form = document.getElementById('viz-form');
  if (!form) return;
  form.addEventListener('submit', function(){
    setTimeout(() => {
      const container = document.getElementById('chart-container') || document.documentElement;
      container.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 300);
  });
})();
