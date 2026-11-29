const prompt = document.querySelector('#agent-prompt');
const copyButton = document.querySelector('#copy-prompt');
const status = document.querySelector('#copy-status');

copyButton.hidden = false;
copyButton.addEventListener('click', async () => {
    try {
        await navigator.clipboard.writeText(prompt.value);
        status.textContent = 'Copied.';
    } catch {
        prompt.focus();
        prompt.select();
        status.textContent = 'Prompt selected. Copy it with your keyboard or device menu.';
    }
});
