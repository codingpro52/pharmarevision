// Run whenever the quiz page is displayed
window.addEventListener("pageshow", function () {

    // Locate the active question card
    const questionCard = document.getElementById("active-question");

    // Only scroll if an active question exists on the page
    if (questionCard) {

        // Automatically position the question at the top of the screen
        requestAnimationFrame(function () {
            questionCard.scrollIntoView({
                behavior: "instant",
                block: "start"
            });
        });

    }
});

// Prevent multiple quiz requests from running simultaneously
let quizLoading = false;


// Load updated quiz content without refreshing the entire page
async function loadQuiz(url, method = "GET", formData = null) {

    // Prevent accidental double-clicks
    if (quizLoading) return;

    quizLoading = true;

    try {

        // Send a request to the Django backend
        const response = await fetch(url, {
            method: method,
            body: formData
        });

        // Check whether the request was successful
        if (!response.ok) {
            throw new Error("Unable to load quiz");
        }

        // Retrieve the HTML returned by Django
        const html = await response.text();

        // Convert the returned HTML into a document
        const parser = new DOMParser();
        const newDocument = parser.parseFromString(html, "text/html");

        // Locate the updated and existing quiz sections
        const newQuiz = newDocument.querySelector(".quiz-container");
        const currentQuiz = document.querySelector(".quiz-container");

        // Replace only the quiz section
        if (newQuiz && currentQuiz) {

            currentQuiz.replaceWith(newQuiz);

            // Update the browser tab title
            document.title = newDocument.title;

            // Update the browser URL without reloading
            if (response.url !== window.location.href) {

                if (method === "POST") {
                    history.replaceState({}, "", response.url);
                } else {
                    history.pushState({}, "", response.url);
                }
            }

            // Automatically position the active question
            const questionCard = document.getElementById("active-question");

            if (questionCard) {
                questionCard.scrollIntoView({
                    behavior: "instant",
                    block: "start"
                });
            }

        } else {

            // Navigate normally if Django returns a different page
            window.location.assign(response.url);
        }

    } catch (error) {

        // Display errors without automatically resubmitting answers
        console.error("Quiz loading error:", error);

        alert("Unable to update the quiz. Please refresh and try again.");

    } finally {

        // Allow the next request
        quizLoading = false;
    }
}


// Handle quiz navigation links
document.addEventListener("click", function (event) {

    // Respect cancelled confirmations and new-tab shortcuts
    if (event.defaultPrevented || event.metaKey ||
        event.ctrlKey || event.shiftKey || event.altKey) return;

    // Find the link that was clicked
    const link = event.target.closest(".quiz-container a");

    if (!link || link.target || link.hasAttribute("download")) return;

    const url = new URL(link.href);

    // Only intercept internal quiz navigation links
    if (url.origin === window.location.origin &&
        url.pathname.startsWith("/quiz/")) {

        // Prevent the normal page reload
        event.preventDefault();

        // Load the requested question
        loadQuiz(link.href);
    }
});


// Handle quiz forms without reloading the page
document.addEventListener("submit", function (event) {

    // Respect cancelled confirmation messages
    if (event.defaultPrevented) return;

    const form = event.target;

    // Only handle POST forms inside the quiz
    if (!form.closest(".quiz-container") ||
        form.method.toUpperCase() !== "POST") return;

    // Prevent normal form submission
    event.preventDefault();

    // Collect form data, including the Django CSRF token
    const formData = new FormData(form);

    // Submit the form asynchronously
    // Retrieve the actual form submission URL
    const formUrl = form.getAttribute("action") || window.location.href;

    // Submit the form asynchronously
    loadQuiz(formUrl, "POST", formData);
});


// Keep browser back and forward navigation working
window.addEventListener("popstate", function () {
    window.location.reload();
});


// =========================================
// RESPONSIVE MOBILE NAVIGATION
// =========================================

document.addEventListener("DOMContentLoaded", function () {

    // Retrieve the hamburger button and navigation links
    const menuToggle = document.getElementById("menu-toggle");
    const navigation = document.getElementById("main-navigation");

    // Prevent errors if the elements are unavailable
    if (!menuToggle || !navigation) {
        return;
    }

    // Open or close the mobile menu
    menuToggle.addEventListener("click", function () {

        const isOpen = navigation.classList.toggle("is-open");

        // Animate the hamburger icon
        menuToggle.classList.toggle("active", isOpen);

        // Update accessibility information
        menuToggle.setAttribute("aria-expanded", String(isOpen));

    });

    // Close the menu when a navigation link is clicked
    navigation.querySelectorAll("a").forEach(function (link) {

        link.addEventListener("click", function () {

            navigation.classList.remove("is-open");
            menuToggle.classList.remove("active");
            menuToggle.setAttribute("aria-expanded", "false");

        });

    });

    // Allow keyboard users to close the menu
    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape" &&
            navigation.classList.contains("is-open")) {

            navigation.classList.remove("is-open");
            menuToggle.classList.remove("active");
            menuToggle.setAttribute("aria-expanded", "false");
            menuToggle.focus();

        }

    });

});

// =========================================
// RESPONSIVE STUDY STREAK
// =========================================

function initializeStudyStreak() {

    // Retrieve the existing navigation elements
    const streak = document.querySelector(".nav-streak");
    const desktopSlot = document.getElementById("desktop-streak-slot");
    const mobileActions = document.querySelector(".nav-actions");

    // Stop if the student is not logged in
    if (!streak || !desktopSlot || !mobileActions) {
        return;
    }

    const toggle = streak.querySelector(".nav-streak-toggle");

    // Match the existing hamburger menu breakpoint
    const mobileScreen = window.matchMedia("(max-width: 1150px)");

    let pinned = false;

    // Open the weekly tracker
    function openTracker() {

        streak.classList.add("is-open");
        toggle.setAttribute("aria-expanded", "true");

    }

    // Close the weekly tracker
    function closeTracker() {

        pinned = false;

        streak.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");

    }

    // Move the same streak element between desktop and mobile
    function positionStreak() {

        closeTracker();

        if (mobileScreen.matches) {

            // Place the streak before the hamburger button
            mobileActions.prepend(streak);

        } else {

            // Restore its position beside My Account
            desktopSlot.after(streak);

        }

    }

    // Open the tracker when hovering with a mouse
    streak.addEventListener("pointerenter", function (event) {

        if (event.pointerType === "mouse") {
            openTracker();
        }

    });

    // Close the tracker when the mouse leaves,
    // unless the student has clicked to keep it open
    streak.addEventListener("pointerleave", function (event) {

        if (event.pointerType === "mouse" && !pinned) {
            closeTracker();
        }

    });

    // Allow clicking or tapping the streak button
    toggle.addEventListener("click", function () {

        if (pinned) {

            closeTracker();

        } else {

            pinned = true;
            openTracker();

        }

    });

    // Close when clicking outside the tracker
    document.addEventListener("click", function (event) {

        if (!streak.contains(event.target)) {
            closeTracker();
        }

    });

    // Close when pressing Escape
    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {
            closeTracker();
        }

    });

    // Reposition when the screen crosses the breakpoint
    mobileScreen.addEventListener("change", positionStreak);

    // Set the correct position when the page loads
    positionStreak();

}

// Initialize after the page is ready
if (document.readyState === "loading") {

    document.addEventListener(
        "DOMContentLoaded",
        initializeStudyStreak
    );

} else {

    initializeStudyStreak();

}