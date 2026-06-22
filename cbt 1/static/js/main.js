/**
 * CDT Examination System — Main JavaScript
 */

/**
 * Toggle password field visibility.
 * @param {string} fieldId - The input field ID
 * @param {HTMLElement} btn - The button element
 */
function togglePassword(fieldId, btn) {
    const input = document.getElementById(fieldId);
    if (!input) return;
    const isHidden = input.type === 'password';
    input.type = isHidden ? 'text' : 'password';
    btn.textContent = isHidden ? '🙈' : '👁';
}

// Drag-and-drop for file upload areas
document.addEventListener('DOMContentLoaded', () => {
    const uploadArea = document.querySelector('.file-upload-area');
    const fileInput = document.getElementById('questions_file');

    if (uploadArea && fileInput) {
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.style.borderColor = '#1a3a6c';
            uploadArea.style.background = '#eff3fb';
        });

        uploadArea.addEventListener('dragleave', () => {
            uploadArea.style.borderColor = '';
            uploadArea.style.background = '';
        });

        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                fileInput.files = files;
                const nameEl = document.getElementById('file-name');
                const textEl = document.querySelector('.file-upload-text');
                if (nameEl) nameEl.textContent = files[0].name;
                if (textEl) textEl.textContent = files[0].name;
            }
            uploadArea.style.borderColor = '';
            uploadArea.style.background = '';
        });
    }
});
