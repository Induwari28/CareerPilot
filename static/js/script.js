// AI assistance: ChatGPT helped scaffold deletion confirmation.
// Server-side ownership and CSRF checks are still required.
document.addEventListener('submit', (event) => {
    const message = event.target.dataset.confirm;
    if (message && !window.confirm(message)) {
        event.preventDefault();
    }
});
