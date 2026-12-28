// =========================================
// MOCK EXAMINATION COUNTDOWN TIMER
// =========================================

const mockTimer = document.getElementById("mock-timer");

if (mockTimer) {

    // Retrieve remaining time calculated by Django
    const remainingMs = Number(
        mockTimer.dataset.remainingMs
    );

    // Use a monotonic clock to display the countdown
    const deadline = performance.now() + remainingMs;

    let expiryHandled = false;

    function updateMockTimer() {

        // Calculate remaining seconds
        const secondsLeft = Math.max(
            0,
            Math.ceil(
                (deadline - performance.now()) / 1000
            )
        );

        // Convert seconds into minutes and seconds
        const minutes = Math.floor(secondsLeft / 60);

        const seconds = secondsLeft % 60;

        // Display the formatted countdown
        mockTimer.textContent =
            String(minutes).padStart(2, "0") +
            ":" +
            String(seconds).padStart(2, "0");

        // Display a warning during the final minute
        mockTimer.classList.toggle(
            "timer-warning",
            secondsLeft <= 60
        );

        // Reload once the examination expires
        if (secondsLeft === 0 && !expiryHandled) {

            expiryHandled = true;

            // Disable further examination submissions
            document.querySelectorAll(
                "#mock-exam-form button, #mock-exam-form input"
            ).forEach(function (element) {

                element.disabled = true;

            });

            // Django verifies and finalises the expired attempt
            window.location.reload();

        }

    }

    // Update the countdown regularly
    setInterval(updateMockTimer, 250);

    // Recheck the countdown when returning to the page
    document.addEventListener(
        "visibilitychange",
        updateMockTimer
    );

    updateMockTimer();

}


// =========================================
// EXAMINATION SUBMISSION CONFIRMATION
// =========================================

// =========================================
// AUTOMATIC EXAMINATION ANSWER SAVING
// =========================================

const mockExamForm = document.getElementById("mock-exam-form");

if (mockExamForm) {

    const autosaveStatus = document.getElementById(
        "mock-autosave-status"
    );

    const autosaveUrl = mockExamForm.dataset.autosaveUrl;

    const csrfToken = mockExamForm.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    ).value;

    const answerOptions = mockExamForm.querySelectorAll(
        'input[name="selected_option"]'
    );

    // Track pending answer changes
    let queuedOption = null;

    let savePromise = null;

    let waitingToSubmit = false;

    let replayingSubmission = false;

    let examEnded = false;

    // Hide the manual save button when automatic saving is available
    const retrySaveButton = document.getElementById(
        "mock-retry-save"
    );

    if (retrySaveButton) {

        retrySaveButton.hidden = true;

        retrySaveButton.textContent = "Retry Saving";

    }
    // =====================================
    // UPDATE SAVING STATUS
    // =====================================

    // Update the automatic saving status
    function updateSaveStatus(message, state) {

        autosaveStatus.textContent = message;

        autosaveStatus.dataset.state = state;

        // Only display the retry button if saving fails
        // and the examination is still active
        if (retrySaveButton) {

            retrySaveButton.hidden = (
                state !== "error" || examEnded
            );

        }

    }


    // =====================================
    // UPDATE EXAMINATION PROGRESS
    // =====================================

    function updateExamProgress(data) {

        const answeredCount = document.getElementById(
            "mock-answered-count"
        );

        const unansweredCount = document.getElementById(
            "mock-unanswered-count"
        );

        if (answeredCount) {

            answeredCount.textContent = data.answered_count;

        }

        if (unansweredCount) {

            unansweredCount.textContent = data.unanswered_count;

        }

        // Update the corresponding navigator button
        const navigatorButton = mockExamForm.querySelector(
            `button[value="jump:${data.position}"]`
        );

        if (navigatorButton) {

            navigatorButton.classList.add("answered");

        }

    }


    // =====================================
    // PROCESS PENDING ANSWER CHANGES
    // =====================================

    async function processAnswerQueue() {

        while (queuedOption !== null && !examEnded) {

            // Retrieve the latest selected answer
            const selectedOption = queuedOption;

            queuedOption = null;

            updateSaveStatus(
                "Saving answer...",
                "saving"
            );

            const formData = new FormData();

            formData.append(
                "csrfmiddlewaretoken",
                csrfToken
            );

            formData.append(
                "selected_option",
                selectedOption
            );

            try {

                // Send the answer to Django
                const response = await fetch(
                    autosaveUrl,
                    {
                        method: "POST",
                        body: formData,
                        credentials: "same-origin",
                        keepalive: true
                    }
                );

                // Examination has already ended
                if (response.status === 409) {

                    examEnded = true;

                    queuedOption = null;

                    updateSaveStatus(
                        "Examination ended.",
                        "error"
                    );

                    window.location.reload();

                    return;

                }

                if (!response.ok) {

                    throw new Error(
                        "Unable to save answer."
                    );

                }

                const data = await response.json();

                if (!data.saved) {

                    throw new Error(
                        "Answer was not saved."
                    );

                }

                // Update the examination statistics
                updateExamProgress(data);

                // Confirm saving when no newer answer is waiting
                if (queuedOption === null) {

                    updateSaveStatus(
                        "✓ Answer saved automatically",
                        "saved"
                    );

                }

            } catch (error) {

                console.error(
                    "Automatic answer saving failed:",
                    error
                );

                updateSaveStatus(
                    "Unable to confirm saving. Please retry.",
                    "error"
                );

            }

        }

    }


    // =====================================
    // SAVE WHEN THE STUDENT SELECTS AN ANSWER
    // =====================================

    answerOptions.forEach(function(option) {

        option.addEventListener("change", function() {

            if (examEnded) {

                return;

            }

            // Keep the latest answer selection
            queuedOption = this.value;

            // Avoid overlapping automatic save requests
            if (!savePromise) {

                savePromise = processAnswerQueue().finally(
                    function() {

                        savePromise = null;

                    }
                );

            }

        });

    });


    // =====================================
    // HANDLE NORMAL EXAM FORM SUBMISSIONS
    // =====================================

    mockExamForm.addEventListener(
        "submit",
        async function(event) {

            // Allow a previously confirmed submission
            if (replayingSubmission) {

                return;

            }

            // Prevent repeated submissions while saving
            if (waitingToSubmit || examEnded) {

                event.preventDefault();

                return;

            }

            const clickedButton = event.submitter;

            // Preserve Finish Exam confirmation
            if (
                clickedButton &&
                clickedButton.value === "finish"
            ) {

                const confirmed = window.confirm(
                    "Are you sure you want to finish this examination? You cannot change your answers after submission."
                );

                if (!confirmed) {

                    event.preventDefault();

                    return;

                }

            }

            // Wait for any automatic saving to finish
            // before navigating or submitting the exam
            if (savePromise) {

                event.preventDefault();

                waitingToSubmit = true;

                try {

                    while (savePromise) {

                        await savePromise;

                    }

                    // Do not submit after the timer has ended
                    const timer = document.getElementById(
                        "mock-timer"
                    );

                    if (
                        examEnded ||
                        (timer && timer.textContent === "00:00")
                    ) {

                        return;

                    }

                    // Continue with the original button action
                    replayingSubmission = true;

                    if (clickedButton) {

                        mockExamForm.requestSubmit(clickedButton);

                    } else {

                        mockExamForm.requestSubmit();

                    }

                } finally {

                    replayingSubmission = false;

                    waitingToSubmit = false;

                }

            }

        }
    );

}