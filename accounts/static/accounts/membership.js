
// =========================================
// LIVE MEMBERSHIP COUNTDOWN
// =========================================

(function () {

    // Retrieve all membership countdown elements
    const countdownElements = document.querySelectorAll(
        "[data-membership-countdown]"
    );

    // Stop if the current page has no countdown
    if (countdownElements.length === 0) {

        return;

    }


    // =====================================
    // PREPARE COUNTDOWN TIMERS
    // =====================================

    const timers = Array.from(
        countdownElements
    ).map(function (element) {

        const remainingSeconds = Number(
            element.dataset.remainingSeconds
        );

        return {

            element: element,

            format: element.dataset.membershipCountdown,

            initialSeconds: Number.isFinite(remainingSeconds)
                ? Math.max(0, remainingSeconds)
                : 0,

            startedAt: performance.now(),

            wallStartedAt: Date.now()

        };

    });


    // =====================================
    // FORMAT COUNTDOWN NUMBERS
    // =====================================

    function formatNumber(number) {

        return String(number).padStart(2, "0");

    }


    // =====================================
    // UPDATE MEMBERSHIP COUNTDOWNS
    // =====================================

    function updateCountdowns() {

        let hasActiveTimer = false;

        timers.forEach(function (timer) {

            // Calculate elapsed time rather than
            // subtracting one second on every tick
            const elapsedSeconds = Math.floor(
                Math.max(
                    performance.now() - timer.startedAt,
                    Date.now() - timer.wallStartedAt,
                    0
                ) / 1000
            );

            const remaining = Math.max(
                0,
                timer.initialSeconds - elapsedSeconds
            );

            // Calculate individual time units
            const days = Math.floor(
                remaining / 86400
            );

            const hours = Math.floor(
                (remaining % 86400) / 3600
            );

            const minutes = Math.floor(
                (remaining % 3600) / 60
            );

            const seconds = remaining % 60;

            if (remaining > 0) {

                hasActiveTimer = true;

            }


            // =================================
            // COMPACT NAVBAR COUNTDOWN
            // =================================

            if (timer.format === "compact") {

                if (remaining === 0) {

                    timer.element.textContent = "Trial Ended";

                    const membershipLink = timer.element.closest(
                        ".nav-membership"
                    );

                    if (membershipLink) {

                        membershipLink.classList.remove(
                            "membership-active"
                        );

                        membershipLink.classList.add(
                            "membership-expired"
                        );
                        // Update the compact desktop membership label
                        const compactLabel = membershipLink.querySelector(
                            ".nav-membership-compact"
                        );

                        if (compactLabel) {
                            compactLabel.textContent = "JOIN";
                        }

                    }

                } else if (days > 0) {

                    timer.element.textContent =
                        `Trial · ${days}d ${hours}h`;

                } else if (hours > 0) {

                    timer.element.textContent =
                        `Trial · ${hours}h ${minutes}m`;

                } else if (minutes > 0) {

                    timer.element.textContent =
                        `Trial · ${minutes}m ${seconds}s`;

                } else {

                    timer.element.textContent =
                        `Trial · ${seconds}s`;

                }

            }


            // =================================
            // DETAILED MEMBERSHIP COUNTDOWN
            // =================================

            if (timer.format === "detailed") {

                const values = {
                    days: days,
                    hours: hours,
                    minutes: minutes,
                    seconds: seconds
                };

                Object.entries(values).forEach(
                    function ([unit, value]) {

                        const display = timer.element.querySelector(
                            `[data-countdown-unit="${unit}"]`
                        );

                        if (display) {

                            display.textContent = formatNumber(
                                value
                            );

                        }

                    }
                );

                // Update the message after expiration
                if (remaining === 0) {

                    const message = timer.element.querySelector(
                        "[data-countdown-message]"
                    );

                    if (message) {

                        message.textContent =
                            "Your free trial has ended. " +
                            "Refresh this page to view your access status.";

                    }

                    timer.element.classList.add(
                        "countdown-expired"
                    );

                }

            }

        });

        return hasActiveTimer;

    }


    // =====================================
    // START THE COUNTDOWN
    // =====================================

    // Display the current time immediately
    if (updateCountdowns()) {

        // Update all countdowns every second
        const interval = window.setInterval(function () {

            if (!updateCountdowns()) {

                window.clearInterval(interval);

            }

        }, 1000);

    }

    // Recalculate when returning to the browser tab
    document.addEventListener(
        "visibilitychange",
        function () {

            if (!document.hidden) {

                updateCountdowns();

            }

        }
    );

})();
