// JavaScript for School Election Portal

document.addEventListener('DOMContentLoaded', function() {
    // ----------------------------------------------------
    // 1. Dark / Light Mode Toggle
    // ----------------------------------------------------
    const themeToggleBtn = document.getElementById('theme-toggle');
    const themeIcon = document.getElementById('theme-icon');
    const htmlElement = document.documentElement;

    // Load saved theme or check system preferences
    const savedTheme = localStorage.getItem('theme');
    const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    
    if (savedTheme) {
        setTheme(savedTheme);
    } else {
        setTheme(systemPrefersDark ? 'dark' : 'light');
    }

    if (themeToggleBtn) {
        themeToggleBtn.addEventListener('click', () => {
            const currentTheme = htmlElement.getAttribute('data-bs-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
            setTheme(newTheme);
        });
    }

    function setTheme(theme) {
        htmlElement.setAttribute('data-bs-theme', theme);
        localStorage.setItem('theme', theme);
        
        if (themeIcon) {
            if (theme === 'dark') {
                themeIcon.className = 'fa-solid fa-sun text-warning fs-5';
            } else {
                themeIcon.className = 'fa-solid fa-moon text-secondary fs-5';
            }
        }
    }

    // ----------------------------------------------------
    // 2. Voting Card Selection Interactive Flow
    // ----------------------------------------------------
    const cards = document.querySelectorAll('.candidate-card-wrapper');
    
    cards.forEach(wrapper => {
        wrapper.addEventListener('click', function(e) {
            // If the user clicked directly on the radio, let it handle the event.
            // Otherwise, trigger the radio click manually.
            const radio = this.querySelector('input[type="radio"]');
            if (e.target !== radio) {
                radio.checked = true;
                // Trigger change event to trigger styling update
                radio.dispatchEvent(new Event('change'));
            }
        });
    });

    // Update active styles when radio buttons change state
    const radios = document.querySelectorAll('.candidate-card-wrapper input[type="radio"]');
    radios.forEach(radio => {
        radio.addEventListener('change', function() {
            const positionName = this.name;
            // Unselect all cards in the same position group
            const groupRadios = document.querySelectorAll(`input[name="${positionName}"]`);
            groupRadios.forEach(r => {
                const card = r.closest('.candidate-card');
                if (card) {
                    card.classList.remove('selected');
                }
            });

            // Select current card
            if (this.checked) {
                const card = this.closest('.candidate-card');
                if (card) {
                    card.classList.add('selected');
                }
                
                // Clear validation error styling if it was present
                const section = this.closest('.position-section');
                if (section) {
                    section.classList.remove('validation-error');
                    const errorMsg = section.querySelector('.validation-error-msg');
                    if (errorMsg) {
                        errorMsg.style.display = 'none';
                    }
                }
            }
        });
    });

    // ----------------------------------------------------
    // 3. Voting Form Submission & Modal Validation
    // ----------------------------------------------------
    const votingForm = document.getElementById('votingForm');
    const confirmModalEl = document.getElementById('confirmVoteModal');
    
    if (votingForm && confirmModalEl) {
        const confirmModal = new bootstrap.Modal(confirmModalEl);
        const modalSummaryList = document.getElementById('modalSummaryList');
        const submitVoteBtn = document.getElementById('submitVoteBtn');
        
        votingForm.addEventListener('submit', function(e) {
            e.preventDefault(); // Stop raw submission
            
            // Fetch all position groups
            const sections = document.querySelectorAll('.position-section');
            let allFilled = true;
            let firstErrorSection = null;
            const selections = [];

            sections.forEach(section => {
                const positionName = section.getAttribute('data-position');
                const checkedRadio = section.querySelector('input[type="radio"]:checked');
                
                if (!checkedRadio) {
                    allFilled = false;
                    section.classList.add('validation-error');
                    
                    const errorMsg = section.querySelector('.validation-error-msg');
                    if (errorMsg) {
                        errorMsg.style.display = 'block';
                    }
                    
                    if (!firstErrorSection) {
                        firstErrorSection = section;
                    }
                } else {
                    // Collect selected candidate details for the summary modal
                    const candidateName = checkedRadio.getAttribute('data-candidate-name');
                    const candidateClass = checkedRadio.getAttribute('data-candidate-class');
                    selections.push({
                        position: positionName,
                        name: candidateName,
                        class: candidateClass
                    });
                }
            });

            if (!allFilled) {
                // Focus/scroll to the first validation error
                if (firstErrorSection) {
                    firstErrorSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
                
                // Show generic alert/toast warning
                const alertContainer = document.getElementById('validationAlertContainer');
                if (alertContainer) {
                    alertContainer.innerHTML = `
                        <div class="alert alert-danger border-0 shadow-sm d-flex align-items-center gap-3 p-3 rounded-4" role="alert">
                            <i class="fa-solid fa-triangle-exclamation fs-4"></i>
                            <div>
                                <strong>Incomplete Ballot!</strong> Please select exactly one candidate for every position before casting your vote.
                            </div>
                        </div>
                    `;
                    alertContainer.scrollIntoView({ behavior: 'smooth', block: 'top' });
                }
                return;
            }

            // If we have selected a candidate for all positions, build the modal summary
            if (modalSummaryList) {
                modalSummaryList.innerHTML = ''; // Reset
                selections.forEach(item => {
                    const li = document.createElement('li');
                    li.className = 'list-group-item d-flex justify-content-between align-items-center py-2 border-0 border-bottom bg-transparent';
                    li.innerHTML = `
                        <div>
                            <span class="fw-semibold text-muted d-block" style="font-size: 0.8rem;">${item.position}</span>
                            <span class="fw-bold">${item.name}</span>
                        </div>
                        <span class="badge bg-secondary-subtle text-secondary rounded-pill">${item.class}</span>
                    `;
                    modalSummaryList.appendChild(li);
                });
            }

            // Open the confirmation modal
            confirmModal.show();
        });

        // Handle the final submission when confirmed
        if (submitVoteBtn) {
            submitVoteBtn.addEventListener('click', function() {
                // Disable button to prevent double submission
                this.disabled = true;
                this.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Recording your vote...';
                votingForm.submit();
            });
        }
    }
});
