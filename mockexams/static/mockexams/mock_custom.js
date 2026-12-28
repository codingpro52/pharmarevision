
// =========================================
// LIVE CUSTOM EXAM QUESTION AVAILABILITY
// =========================================

const customExamForm = document.getElementById(
    "custom-exam-form"
);

if (customExamForm) {

    const countUrl = customExamForm.dataset.countUrl;

    const availabilityCard = document.getElementById(
        "custom-availability"
    );

    const countDisplay = document.getElementById(
        "available-question-count"
    );

    const messageDisplay = document.getElementById(
        "availability-message"
    );

    const questionCountField = customExamForm.querySelector(
        '[name="question_count"]'
    );

    const difficultyField = customExamForm.querySelector(
        '[name="difficulty"]'
    );

    let availableCount = null;

    let requestController = null;

    let debounceTimer = null;


    // =====================================
    // UPDATE AVAILABILITY MESSAGE
    // =====================================

    function updateAvailabilityMessage() {

        if (availableCount === null) {

            return;

        }

        const requestedCount = Number(
            questionCountField.value
        );

        countDisplay.textContent = availableCount;

        // No eligible questions
        if (availableCount === 0) {

            availabilityCard.dataset.state = "error";

            messageDisplay.textContent =
                "No eligible questions are available for these selections.";

        }

        // Insufficient questions
        else if (requestedCount > availableCount) {

            availabilityCard.dataset.state = "error";

            messageDisplay.textContent =
                `Only ${availableCount} questions are available. ` +
                "Please reduce your requested quantity or select more topics.";

        }

        // Sufficient questions
        else {

            availabilityCard.dataset.state = "success";

            messageDisplay.textContent =
                "✓ Enough questions are available for your examination.";

        }

    }


    // =====================================
    // FETCH AVAILABLE QUESTION COUNT
    // =====================================

    async function fetchQuestionCount() {

        // Retrieve selected topics
        const selectedTopics = customExamForm.querySelectorAll(
            'input[name="topics"]:checked'
        );

        // Retrieve selected subtopics
        const selectedSubtopics = customExamForm.querySelectorAll(
            'input[name="subtopics"]:checked'
        );

        // Do not send a request without a selection
        if (
            selectedTopics.length === 0 &&
            selectedSubtopics.length === 0
        ) {

            availableCount = null;

            countDisplay.textContent = "—";

            availabilityCard.dataset.state = "neutral";

            messageDisplay.textContent =
                "Select topics or subtopics to check question availability.";

            return;

        }

        // Create request parameters
        const parameters = new URLSearchParams();

        selectedTopics.forEach(function(topic) {

            parameters.append("topics", topic.value);

        });

        selectedSubtopics.forEach(function(subtopic) {

            parameters.append("subtopics", subtopic.value);

        });

        parameters.append(
            "difficulty",
            difficultyField.value
        );

        // Retrieve the selected question mode
        const selectedSource = customExamForm.querySelector(
            'input[name="question_source"]:checked'
        );

        // Include the question mode in the request
        parameters.append(
            "question_source",
            selectedSource ? selectedSource.value : "all"
        );

        // Create a controller for this request
        const controller = new AbortController();

        requestController = controller;

        availableCount = null;

        countDisplay.textContent = "—";

        availabilityCard.dataset.state = "loading";

        messageDisplay.textContent =
            "Checking available questions...";

        try {

            const response = await fetch(
                `${countUrl}?${parameters.toString()}`,
                {
                    method: "GET",
                    credentials: "same-origin",
                    cache: "no-store",
                    signal: controller.signal
                }
            );

            if (!response.ok) {

                throw new Error(
                    "Unable to retrieve question availability."
                );

            }

            const data = await response.json();

            // Ignore outdated responses
            if (requestController !== controller) {

                return;

            }

            if (
                !data.valid ||
                !Number.isInteger(data.available_count)
            ) {

                throw new Error("Invalid availability response.");

            }

            availableCount = data.available_count;

            updateAvailabilityMessage();

        } catch (error) {

            // Ignore deliberately cancelled or outdated requests
            if (
                error.name === "AbortError" ||
                requestController !== controller
            ) {

                return;

            }

            availableCount = null;

            countDisplay.textContent = "—";

            availabilityCard.dataset.state = "error";

            messageDisplay.textContent =
                "Unable to check availability. " +
                "Your selections will be validated when you start the exam.";

        }

    }


    // =====================================
    // HANDLE CHANGING FILTERS
    // =====================================

    function scheduleQuestionCount() {

        // Cancel the previous scheduled request
        clearTimeout(debounceTimer);

        // Cancel any outdated network request
        if (requestController) {

            requestController.abort();

            requestController = null;

        }

        // Clear the previous count
        availableCount = null;

        countDisplay.textContent = "—";

        availabilityCard.dataset.state = "loading";

        messageDisplay.textContent =
            "Checking available questions...";

        // Avoid excessive requests when students
        // quickly select several topics
        debounceTimer = setTimeout(
            fetchQuestionCount,
            250
        );

    }


    // =====================================
    // LISTEN FOR FORM CHANGES
    // =====================================

    customExamForm.addEventListener(
        "change",
        function(event) {

            const field = event.target;

            // Recalculate availability when any filter changes
            if (
                field.name === "topics" ||
                field.name === "subtopics" ||
                field.name === "difficulty" ||
                field.name === "question_source"
            ) {

                scheduleQuestionCount();

            }

            // Changing the requested quantity does
            // not require another database request
            if (field.name === "question_count") {

                updateAvailabilityMessage();

            }

        }
    );

    // Check existing selections when the page loads
    fetchQuestionCount();

}
