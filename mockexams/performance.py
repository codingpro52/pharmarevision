# =========================================
# MOCK EXAM PERFORMANCE ANALYSIS
# =========================================

def get_exam_performance(questions):

    topic_results = {}

    subtopic_results = {}

    # Group questions using their original saved
    # topic and subtopic names
    for question in questions:

        topic_name = question.topic_name

        subtopic_key = (
            question.topic_name,
            question.subtopic_name
        )

        # Initialize topic statistics
        if topic_name not in topic_results:

            topic_results[topic_name] = {
                "name": topic_name,
                "total": 0,
                "answered": 0,
                "correct": 0,
            }

        # Initialize subtopic statistics
        if subtopic_key not in subtopic_results:

            subtopic_results[subtopic_key] = {
                "name": question.subtopic_name,
                "topic": topic_name,
                "total": 0,
                "answered": 0,
                "correct": 0,
            }

        # Update both topic and subtopic statistics
        for result in (
            topic_results[topic_name],
            subtopic_results[subtopic_key]
        ):

            result["total"] += 1

            if question.is_answered:

                result["answered"] += 1

            if question.is_correct:

                result["correct"] += 1


    # =====================================
    # CALCULATE PERFORMANCE STATISTICS
    # =====================================

    def prepare_results(results):

        for result in results.values():

            # Calculate incorrect answers
            result["incorrect"] = (
                result["answered"] -
                result["correct"]
            )

            # Calculate unanswered questions
            result["unanswered"] = (
                result["total"] -
                result["answered"]
            )

            # Calculate score including unanswered questions
            result["score"] = (
                result["correct"] * 100 //
                result["total"]
            )

            # Calculate accuracy among answered questions
            result["accuracy"] = (
                round(
                    result["correct"] /
                    result["answered"] * 100
                )
                if result["answered"] else 0
            )

            # Avoid assigning misleading performance
            # categories when too few questions are available
            if result["total"] < 5:

                result["level"] = "limited"

                result["level_label"] = "Limited data"

            elif result["score"] >= 80:

                result["level"] = "strong"

                result["level_label"] = "Strong"

            elif result["score"] >= 60:

                result["level"] = "developing"

                result["level_label"] = "Developing"

            else:

                result["level"] = "weak"

                result["level_label"] = "Needs attention"

        # Display lowest-scoring areas first
        return sorted(
            results.values(),
            key=lambda item: (
                item["score"],
                item["name"]
            )
        )

    # Return both performance breakdowns
    return {

        "topics": prepare_results(topic_results),

        "subtopics": prepare_results(subtopic_results),

    }