// Form validation with inline error display
(function() {
    'use strict';

    // Add validation to all forms
    const forms = document.querySelectorAll('form[novalidate]');
    
    Array.from(forms).forEach(form => {
        form.addEventListener('submit', event => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
                
                // Show inline errors
                const invalidFields = form.querySelectorAll(':invalid');
                invalidFields.forEach(field => {
                    showFieldError(field);
                });
            }
            form.classList.add('was-validated');
        }, false);
        
        // Real-time validation
        const inputs = form.querySelectorAll('input, textarea, select');
        inputs.forEach(input => {
            input.addEventListener('blur', () => {
                if (form.classList.contains('was-validated')) {
                    if (!input.checkValidity()) {
                        showFieldError(input);
                    } else {
                        clearFieldError(input);
                    }
                }
            });
            
            input.addEventListener('input', () => {
                if (form.classList.contains('was-validated') && input.checkValidity()) {
                    clearFieldError(input);
                }
            });
        });
    });
    
    function showFieldError(field) {
        field.classList.add('is-invalid');
        field.classList.remove('is-valid');
        
        let feedback = field.parentElement.querySelector('.invalid-feedback');
        if (!feedback) {
            feedback = document.createElement('div');
            feedback.className = 'invalid-feedback';
            field.parentElement.appendChild(feedback);
        }
        
        if (field.validity.valueMissing) {
            feedback.textContent = 'This field is required.';
        } else if (field.validity.typeMismatch) {
            feedback.textContent = `Please enter a valid ${field.type}.`;
        } else if (field.validity.tooShort) {
            feedback.textContent = `Minimum length is ${field.minLength} characters.`;
        } else if (field.validity.tooLong) {
            feedback.textContent = `Maximum length is ${field.maxLength} characters.`;
        } else if (field.validity.rangeUnderflow) {
            feedback.textContent = `Minimum value is ${field.min}.`;
        } else if (field.validity.rangeOverflow) {
            feedback.textContent = `Maximum value is ${field.max}.`;
        } else {
            feedback.textContent = 'Please enter a valid value.';
        }
    }
    
    function clearFieldError(field) {
        field.classList.remove('is-invalid');
        field.classList.add('is-valid');
    }
    
    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
})();
