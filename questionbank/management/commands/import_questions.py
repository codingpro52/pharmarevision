import csv 
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from questionbank.models import Topic, Subtopics, Question, AnswerOption

class Command(BaseCommand):
    help = "Import MCQs from a CSV file"

    def add_arguments(self, parser):
        parser.add_argument("file_path", type=str)

    @transaction.atomic
    def handle(self, *args, **options):
        
        file_path = options["file_path"]
        imported = 0
        skipped = 0

        with open(file_path, encoding="utf-8-sig", newline="") as file:

            reader = csv.DictReader(file)

            for row in reader:

                correct_answer = row["correct_answer"].strip().upper()

                if correct_answer not in ["A", "B", "C", "D", "E"]:
                    raise CommandError(
                        f"Invalid answer on CSV row {reader.line_num}"
                    )

                difficulty = row["difficulty"].strip().lower()

                if difficulty not in ["easy", "medium", "hard"]:
                    raise CommandError(
                        f"Invalid difficulty on CSV row {reader.line_num}"
                    )

                answer_options = {
                    letter: row[f"option_{letter.lower()}"].strip()
                    for letter in "ABCDE"
                }

                if not all(answer_options.values()):
                    raise CommandError(
                        f"Missing answer option on CSV row {reader.line_num}"
                    )

                topic, _ = Topic.objects.get_or_create(
                    name=row["topic"].strip()
                )

                subtopic, _ = Subtopic.objects.get_or_create(
                    topic=topic,
                    name=row["subtopic"].strip()
                )

                question_text = row["question_text"].strip()

                if Question.objects.filter(
                    subtopic=subtopic,
                    question_text=question_text
                ).exists():
                    skipped += 1
                    continue

                question = Question.objects.create(
                    subtopic=subtopic,
                    question_text=question_text,
                    explanation=row["explanation"],
                    reference=row["reference"],
                    difficulty=difficulty
                )

                for letter, answer_text in answer_options.items():

                    AnswerOption.objects.create(
                        question=question,
                        answer_text=answer_text,
                        is_correct=(letter == correct_answer)
                    )

                imported += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported: {imported} | Skipped duplicates: {skipped}"
            )
        )